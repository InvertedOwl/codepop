"""open_rating_complaint (LLD RateDrink steps 3-4, the chatbot's half)."""

from unittest import mock

from django.test import TestCase
from django.utils import timezone

from chatbot.models import ChatMessage, SupportTicket
from chatbot.services import open_rating_complaint
from chatbot.tests.factories import make_order, make_staff
from common.models import SyncOutbox
from common.testing import make_store, make_user, make_world, stock
from users import services as users_services
from users.tests.factories import make_rating

NOTIFY = "notifications.services.notify"


class RatingComplaintTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.store = self.world.store
        self.manager = make_staff(self.store)
        self.alice = make_user(self.store)
        self.drink = self.world.drinks["dirty_coke"]
        self.order = make_order(self.alice, self.store, self.drink)
        self.rating = make_rating(self.alice, self.drink, 2, order_id=self.order.id)

    def test_low_rating_opens_a_complaint_with_the_comment_and_tells_the_managers(self):
        with mock.patch(NOTIFY) as notify:
            ticket_id = open_rating_complaint(self.rating, "  Way too sweet  ")

        ticket = SupportTicket.objects.get(id=ticket_id)
        self.assertEqual(
            (ticket.type, ticket.status, ticket.user, ticket.store, ticket.order_id, ticket.rating),
            (SupportTicket.COMPLAINT, SupportTicket.OPEN, self.alice, self.store, self.order.id, self.rating),
        )
        message = ticket.messages.get()
        self.assertEqual((message.sender, message.sender_user, message.message), ("user", None, "Way too sweet"))

        notify.assert_called_once()
        recipients, type_, text = notify.call_args.args
        self.assertEqual(list(recipients), [self.manager])
        self.assertEqual(type_, "other")
        self.assertIn("Dirty Coke", text)
        self.assertNotIn("sweet", text)  # the comment stays in the ticket
        self.assertEqual(notify.call_args.kwargs, {"store": self.store, "order": self.order})

    def test_ticket_rows_go_to_the_sync_outbox(self):
        with mock.patch(NOTIFY):
            ticket_id = open_rating_complaint(self.rating, "Flat")
        tables = set(SyncOutbox.objects.values_list("entity_type", flat=True))
        self.assertTrue({"supportTicket", "chatMessage"} <= tables)
        self.assertTrue(SyncOutbox.objects.filter(entity_id=ticket_id).exists())

    def test_no_comment_adds_no_message(self):
        with mock.patch(NOTIFY):
            ticket_id = open_rating_complaint(self.rating, "   ")
        self.assertFalse(ChatMessage.objects.filter(ticket_id=ticket_id).exists())

    def test_an_unresolved_ticket_only_gets_the_new_comment(self):
        with mock.patch(NOTIFY):
            first = open_rating_complaint(self.rating, "Flat")
        with mock.patch(NOTIFY) as notify:
            second = open_rating_complaint(self.rating, "Still flat")
        self.assertEqual(first, second)
        self.assertEqual(SupportTicket.objects.count(), 1)
        self.assertEqual(
            list(ChatMessage.objects.order_by("created_at", "version").values_list("message", flat=True)),
            ["Flat", "Still flat"],
        )
        notify.assert_not_called()

    def test_a_resolved_ticket_is_reopened_for_the_new_order(self):
        with mock.patch(NOTIFY):
            ticket_id = open_rating_complaint(self.rating, "Flat")
        SupportTicket.objects.filter(id=ticket_id).update(
            status=SupportTicket.RESOLVED, resolved_at=timezone.now(), resolved_by=self.manager
        )
        other_store = make_store("Logan North")
        nora = make_staff(other_store, "nora")
        for ing in self.world.ingredients.values():
            stock(other_store, ing)
        new_order = make_order(self.alice, other_store, self.drink)
        self.rating.order_id = new_order.id
        self.rating.save()

        with mock.patch(NOTIFY) as notify:
            again = open_rating_complaint(self.rating, "Flat again")

        self.assertEqual(again, ticket_id)
        ticket = SupportTicket.objects.get(id=ticket_id)
        self.assertEqual(ticket.status, SupportTicket.OPEN)
        self.assertIsNone(ticket.resolved_at)
        self.assertIsNone(ticket.resolved_by)
        self.assertEqual((ticket.store, ticket.order_id), (other_store, new_order.id))
        self.assertEqual(ticket.messages.count(), 2)
        self.assertEqual(list(notify.call_args.args[0]), [nora])

    def test_a_store_with_no_managers_still_gets_the_ticket(self):
        self.manager.staff_assignments.all().get().delete()
        with mock.patch(NOTIFY) as notify:
            ticket_id = open_rating_complaint(self.rating)
        self.assertTrue(SupportTicket.objects.filter(id=ticket_id).exists())
        notify.assert_not_called()

    def test_rate_drink_returns_the_ticket_it_opened(self):
        """End to end through RateDrink (users): 1 star opens a ticket; 5 stars does not."""
        order = make_order(self.alice, self.store, self.world.drinks["cherry_sprite"])
        rating, ticket_id = users_services.rate_drink(
            self.alice, drink_id=self.world.drinks["cherry_sprite"].id, order_id=order.id, rating=1, comment="Warm"
        )
        ticket = SupportTicket.objects.get(id=ticket_id)
        self.assertEqual(ticket.rating, rating)
        self.assertEqual(ticket.messages.get().message, "Warm")

        _, no_ticket = users_services.rate_drink(self.alice, drink_id=self.drink.id, order_id=self.order.id, rating=5)
        self.assertIsNone(no_ticket)
