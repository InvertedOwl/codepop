"""Database rules for supportTicket and chatMessage (LLD > Support and Notifications)."""

from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from chatbot.models import ChatMessage, SupportTicket
from chatbot.tests.factories import make_message, make_staff, make_ticket
from common.testing import make_user, make_world
from users.tests.factories import make_rating


class SupportTicketModelTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.store = self.world.store
        self.alice = make_user(self.store)

    def test_open_ticket_saves_with_defaults(self):
        ticket = make_ticket(user=self.alice, store=self.store)
        self.assertEqual(ticket.status, SupportTicket.OPEN)
        self.assertIsNone(ticket.resolved_at)
        self.assertIsNone(ticket.resolved_by)

    def test_guest_ticket_with_no_user_or_store_is_allowed(self):
        make_ticket(type=SupportTicket.OTHER)

    def test_bad_type_or_status_is_rejected(self):
        for field, value in (("type", "praise"), ("status", "closed")):
            with self.subTest(field=field):
                with self.assertRaises(IntegrityError), transaction.atomic():
                    make_ticket(user=self.alice, **{field: value})

    def test_resolved_needs_resolved_at(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_ticket(user=self.alice, status=SupportTicket.RESOLVED, resolved_at=None)

    def test_only_resolved_tickets_have_resolved_at(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_ticket(user=self.alice, status=SupportTicket.OPEN, resolved_at=timezone.now())

    def test_only_resolved_tickets_have_a_resolver(self):
        manager = make_staff(self.store)
        make_ticket(user=self.alice, status=SupportTicket.RESOLVED, resolved_by=manager)
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_ticket(user=self.alice, status=SupportTicket.ESCALATED, resolved_by=manager)

    def test_a_rating_opens_at_most_one_ticket(self):
        rating = make_rating(self.alice, self.world.drinks["dirty_coke"], 1)
        make_ticket(user=self.alice, rating=rating)
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_ticket(user=self.alice, rating=rating)

    def test_deleting_the_rating_keeps_the_ticket(self):
        rating = make_rating(self.alice, self.world.drinks["dirty_coke"], 1)
        ticket = make_ticket(user=self.alice, rating=rating)
        rating.delete()
        ticket.refresh_from_db()
        self.assertIsNone(ticket.rating_id)


class ChatMessageModelTests(TestCase):
    def setUp(self):
        self.store = make_world().store
        self.alice = make_user(self.store)
        self.ticket = make_ticket(user=self.alice, store=self.store)

    def test_user_and_ai_messages_have_no_sender_user(self):
        make_message(self.ticket, sender=ChatMessage.USER)
        make_message(self.ticket, "How can I help?", sender=ChatMessage.AI)
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_message(self.ticket, sender=ChatMessage.USER, sender_user=self.alice)

    def test_staff_messages_record_who_sent_them(self):
        manager = make_staff(self.store)
        make_message(self.ticket, "Sorry about that!", sender=ChatMessage.STAFF, sender_user=manager)
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_message(self.ticket, "Sorry about that!", sender=ChatMessage.STAFF)

    def test_bad_sender_is_rejected(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_message(self.ticket, sender="robot")

    def test_messages_are_deleted_with_their_ticket(self):
        make_message(self.ticket)
        self.ticket.delete()
        self.assertFalse(ChatMessage.objects.exists())
