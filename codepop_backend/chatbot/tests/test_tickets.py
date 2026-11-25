"""GetSupportTickets and ResolveSupportTicket, and their API routes."""

import uuid
from datetime import timedelta
from unittest import mock

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from chatbot import services
from chatbot.models import ChatMessage, SupportTicket
from chatbot.tests.factories import make_message, make_staff, make_ticket
from common.errors import Conflict, InvalidInput, NotFound, NotPermitted
from common.testing import make_store, make_user, make_world
from users import roles
from users.tests.factories import make_rating

NOTIFY = "notifications.services.notify"


class SupportTicketTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.store = self.world.store
        self.manager = make_staff(self.store)
        self.alice = make_user(self.store)
        now = timezone.now()
        rating = make_rating(self.alice, self.world.drinks["dirty_coke"], 1)
        self.oldest = make_ticket(user=self.alice, store=self.store, rating=rating, created_at=now - timedelta(days=3))
        self.newer = make_ticket(user=self.alice, store=self.store, created_at=now - timedelta(days=1))
        self.escalated = make_ticket(
            user=self.alice, store=self.store, status=SupportTicket.ESCALATED, created_at=now - timedelta(hours=1)
        )
        self.done = make_ticket(user=self.alice, store=self.store, status=SupportTicket.RESOLVED)
        make_message(self.oldest, "Way too sweet")
        make_message(self.oldest, "Sorry! What went wrong?", sender=ChatMessage.AI)
        other = make_store("Logan North")
        self.elsewhere = make_ticket(user=self.alice, store=other)

    def ids(self, rows):
        return [row["id"] for row in rows]

    def test_lists_waiting_tickets_escalated_first_then_oldest(self):
        rows = services.get_support_tickets(self.manager)
        self.assertEqual(self.ids(rows), [self.escalated.id, self.oldest.id, self.newer.id])
        first = rows[1]
        self.assertEqual((first["ratingStars"], first["username"]), (1, "alice"))
        self.assertEqual(first["latestMessage"]["message"], "Sorry! What went wrong?")
        self.assertNotIn("email", first)

    def test_filters(self):
        self.assertEqual(self.ids(services.get_support_tickets(self.manager, statuses=["resolved"])), [self.done.id])
        self.assertEqual(self.ids(services.get_support_tickets(self.manager, types=["refund_request"])), [])
        today = timezone.localdate()
        recent = services.get_support_tickets(self.manager, start_date=today - timedelta(days=1), end_date=today)
        self.assertNotIn(self.oldest.id, self.ids(recent))
        self.assertIn(self.escalated.id, self.ids(recent))

    def test_one_ticket_with_every_message(self):
        (row,) = services.get_support_tickets(self.manager, ticket_id=self.oldest.id)
        self.assertEqual([m["message"] for m in row["messages"]], ["Way too sweet", "Sorry! What went wrong?"])
        (resolved,) = services.get_support_tickets(self.manager, ticket_id=self.done.id)  # any status
        self.assertEqual(resolved["status"], "resolved")

    def test_a_super_admin_sees_every_store(self):
        boss = make_user(self.store, "boss", role=roles.SUPER_ADMIN)
        self.assertIn(self.elsewhere.id, self.ids(services.get_support_tickets(boss)))

    def test_errors_and_permissions(self):
        cases = [
            ({"types": ["praise"]}, InvalidInput),
            ({"statuses": ["closed"]}, InvalidInput),
            ({"start_date": timezone.localdate(), "end_date": timezone.localdate() - timedelta(days=1)}, InvalidInput),
            ({"store_id": uuid.uuid4()}, NotFound),
            ({"ticket_id": uuid.uuid4()}, NotFound),
            ({"ticket_id": self.elsewhere.id}, NotFound),  # another store's ticket
            ({"store_id": self.elsewhere.store_id}, NotPermitted),
        ]
        for kwargs, error in cases:
            with self.subTest(kwargs=kwargs), self.assertRaises(error):
                services.get_support_tickets(self.manager, **kwargs)
        for caller in (None, self.alice, make_staff(self.store, "lou", role=roles.REPAIR_STAFF)):
            with self.subTest(caller=caller), self.assertRaises(NotPermitted):
                services.get_support_tickets(caller)

    def test_resolve_with_notes_tells_the_customer(self):
        with mock.patch(NOTIFY) as notify:
            row = services.resolve_support_ticket(self.manager, self.oldest.id, "  We'll make it right.  ")
        self.oldest.refresh_from_db()
        self.assertEqual((self.oldest.status, self.oldest.resolved_by), ("resolved", self.manager))
        self.assertIsNotNone(self.oldest.resolved_at)
        reply = self.oldest.messages.latest("created_at", "version")
        self.assertEqual(
            (reply.sender, reply.sender_user, reply.message), ("staff", self.manager, "We'll make it right.")
        )
        self.assertEqual(row["latestMessage"]["message"], "We'll make it right.")
        recipients, type_, message = notify.call_args.args
        self.assertEqual((recipients, type_), ([self.alice], "other"))
        self.assertIn("see the reply", message)

    def test_resolve_a_guest_ticket_notifies_nobody(self):
        guest = make_ticket(store=self.store, type=SupportTicket.OTHER)
        with mock.patch(NOTIFY) as notify:
            services.resolve_support_ticket(self.manager, guest.id)
        notify.assert_not_called()

    def test_resolve_errors(self):
        with self.assertRaises(Conflict):
            services.resolve_support_ticket(self.manager, self.done.id)
        with self.assertRaises(InvalidInput):
            services.resolve_support_ticket(self.manager, self.newer.id, "x" * 1001)
        with self.assertRaises(NotFound):
            services.resolve_support_ticket(self.manager, self.elsewhere.id)
        with self.assertRaises(NotPermitted):
            services.resolve_support_ticket(self.alice, self.newer.id)
        self.newer.refresh_from_db()
        self.assertEqual(self.newer.status, "open")

    def test_a_refund_waiting_for_review_blocks_resolving(self):
        ticket = make_ticket(user=self.alice, store=self.store, type=SupportTicket.REFUND_REQUEST)
        with mock.patch("orders.models.Refund.objects") as refunds:
            refunds.filter.return_value.exists.return_value = True
            with self.assertRaises(Conflict) as raised:
                services.resolve_support_ticket(self.manager, ticket.id)
        self.assertEqual(raised.exception.code, "refund_pending_review")
        refunds.filter.assert_called_once_with(support_ticket_id=ticket.id, status="requested")

    def test_api(self):
        client = APIClient()
        self.assertEqual(client.get("/api/v1/support/tickets/").status_code, 401)
        client.force_authenticate(self.manager)
        res = client.get("/api/v1/support/tickets/", {"statuses": "open,escalated"})
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(len(res.data["tickets"]), 3)
        self.assertEqual(client.get("/api/v1/support/tickets/", {"types": "praise"}).status_code, 400)
        res = client.get(f"/api/v1/support/tickets/{self.oldest.id}/")
        self.assertEqual(len(res.data["ticket"]["messages"]), 2)
        res = client.post(f"/api/v1/support/tickets/{self.oldest.id}/resolve/", {"notes": "Done"}, format="json")
        self.assertEqual((res.status_code, res.data["ticket"]["status"]), (200, "resolved"))
        res = client.post(f"/api/v1/support/tickets/{self.oldest.id}/resolve/", {}, format="json")
        self.assertEqual(res.status_code, 409)
        client.force_authenticate(self.alice)
        self.assertEqual(client.get("/api/v1/support/tickets/").status_code, 403)
