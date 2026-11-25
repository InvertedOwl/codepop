"""SendChatMessage, GetChatConversation, the chatbot reply job, and their API routes."""

import time
import uuid
from unittest import mock

from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient

from chatbot import services
from chatbot.models import ChatMessage, SupportTicket
from chatbot.tests.factories import make_message, make_order, make_staff, make_ticket
from common.errors import Conflict, InvalidInput, NotFound
from common.providers.ai import FAKE_REPLY, FakeAIProvider
from common.testing import make_user, make_world
from users import roles

NOTIFY = "notifications.services.notify"


class SendChatMessageTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.store = self.world.store
        self.alice = make_user(self.store)
        self.drink = self.world.drinks["dirty_coke"]
        self.order = make_order(self.alice, self.store, self.drink)

    def send(self, message, caller="alice", **kwargs):
        caller = self.alice if caller == "alice" else caller
        with self.captureOnCommitCallbacks(execute=True) as callbacks:
            result = services.send_chat_message(caller, message, **kwargs)
        self.callbacks = callbacks
        return result

    def test_a_new_conversation_is_saved_and_the_chatbot_replies_in_the_worker(self):
        result = self.send("  Do you have sugar-free syrups?  ")
        self.assertTrue(result["replyPending"])  # the reply job runs after the transaction commits
        self.assertIsNone(result["suggestedAction"])
        ticket = SupportTicket.objects.get(id=result["ticket"]["id"])
        self.assertEqual(
            (ticket.type, ticket.status, ticket.user, ticket.store), ("other", "open", self.alice, self.store)
        )
        self.assertEqual(result["message"]["message"], "Do you have sugar-free syrups?")
        self.assertEqual(
            list(ticket.messages.order_by("created_at", "version").values_list("sender", "message")),
            [("user", "Do you have sugar-free syrups?"), ("ai", FAKE_REPLY)],
        )

    def test_a_conversation_about_an_order_is_a_complaint_at_the_orders_store(self):
        result = self.send("My drink was warm", order_id=self.order.id)
        ticket = SupportTicket.objects.get(id=result["ticket"]["id"])
        self.assertEqual((ticket.type, ticket.order_id, ticket.store), ("complaint", self.order.id, self.store))

    def test_refund_and_remake_are_only_suggested_about_an_order(self):
        self.assertIsNone(self.send("How do refunds work?")["suggestedAction"])
        result = self.send("I want a refund please", order_id=self.order.id)
        self.assertEqual(result["suggestedAction"], "refund")
        reply = ChatMessage.objects.filter(ticket_id=result["ticket"]["id"], sender="ai").get()
        self.assertIn("Request refund", reply.message)
        remake = self.send("Can you remake it?", ticket_id=result["ticket"]["id"])
        self.assertEqual(remake["suggestedAction"], "remake")

    def test_asking_for_a_person_escalates_and_tells_managers_and_admins(self):
        manager = make_staff(self.store)
        admin = make_staff(self.store, "ada", role=roles.ADMIN)
        with mock.patch(NOTIFY) as notify:
            result = self.send("Can I talk to a real person?", order_id=self.order.id)
        self.assertEqual(result["ticket"]["status"], "escalated")
        self.assertEqual(result["reply"]["message"], services.ESCALATED_REPLY)
        self.assertFalse(result["replyPending"])
        self.assertEqual(set(notify.call_args.args[0]), {manager, admin})
        self.assertEqual(notify.call_args.kwargs["order"], self.order)
        with mock.patch(NOTIFY) as notify:
            again = self.send("Hello?", ticket_id=result["ticket"]["id"])
        notify.assert_not_called()  # already escalated
        self.assertEqual(again["reply"]["message"], services.ESCALATED_REPLY)

    def test_continuing_a_conversation(self):
        first = self.send("Hi")
        second = self.send("Are you open late?", ticket_id=first["ticket"]["id"])
        self.assertEqual(second["ticket"]["id"], first["ticket"]["id"])
        self.assertEqual(ChatMessage.objects.filter(ticket_id=first["ticket"]["id"]).count(), 4)

    def test_errors(self):
        bob = make_user(self.store, "bob")
        bobs = make_ticket(user=bob, store=self.store, type=SupportTicket.OTHER)
        closed = make_ticket(user=self.alice, store=self.store, status=SupportTicket.RESOLVED)
        mine = make_ticket(user=self.alice, store=self.store, type=SupportTicket.OTHER)
        cases = [
            ("", {}, InvalidInput),
            ("x" * 1001, {}, InvalidInput),
            ("Hi", {"ticket_id": bobs.id}, NotFound),
            ("Hi", {"ticket_id": uuid.uuid4()}, NotFound),
            ("Hi", {"ticket_id": closed.id}, Conflict),
            ("Hi", {"ticket_id": mine.id, "order_id": self.order.id}, InvalidInput),
            ("Hi", {"order_id": make_order(bob, self.store, self.drink).id}, NotFound),
        ]
        for message, kwargs, error in cases:
            with self.subTest(kwargs=kwargs, length=len(message)), self.assertRaises(error):
                services.send_chat_message(self.alice, message, **kwargs)


class GuestChatTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.order = make_order(None, self.world.store, self.world.drinks["dirty_coke"])
        self.code = self.order.pickup_code

    def test_a_guest_chats_about_their_order_with_its_pickup_code(self):
        with self.captureOnCommitCallbacks(execute=True):
            result = services.send_chat_message(
                None, "Where is my drink?", order_id=self.order.id, pickup_code=self.code
            )
        ticket = SupportTicket.objects.get(id=result["ticket"]["id"])
        self.assertIsNone(ticket.user)
        convo = services.get_chat_conversation(None, ticket_id=ticket.id, order_id=self.order.id, pickup_code=self.code)
        self.assertEqual([m["sender"] for m in convo["ticket"]["messages"]], ["user", "ai"])
        listed = services.get_chat_conversation(None, order_id=self.order.id, pickup_code=self.code)
        self.assertEqual([t["id"] for t in listed["tickets"]], [ticket.id])

    def test_guest_errors(self):
        with self.assertRaises(InvalidInput):
            services.send_chat_message(None, "Hi")  # a guest needs an order
        with self.assertRaises(NotFound):
            services.send_chat_message(None, "Hi", order_id=self.order.id, pickup_code="WRONG1")
        account_order = make_order(make_user(self.world.store), self.world.store, self.world.drinks["dirty_coke"])
        with self.assertRaises(NotFound):
            services.send_chat_message(None, "Hi", order_id=account_order.id, pickup_code=account_order.pickup_code)
        with self.assertRaises(InvalidInput):
            services.get_chat_conversation(None)


class ChatReplyJobTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.alice = make_user(self.world.store)
        self.ticket = make_ticket(user=self.alice, store=self.world.store, type=SupportTicket.OTHER)
        self.sent = make_message(self.ticket, "Hello")

    def test_runs_once_per_message(self):
        services.generate_chat_reply(self.ticket.id, self.sent.id)
        services.generate_chat_reply(self.ticket.id, self.sent.id)
        self.assertEqual(self.ticket.messages.filter(sender="ai").count(), 1)

    def test_the_model_gets_only_the_last_ten_messages_of_this_ticket(self):
        for n in range(12):
            make_message(self.ticket, f"message {n}")
        last = make_message(self.ticket, "latest")
        with mock.patch.object(FakeAIProvider, "reply", return_value="Sure!") as reply:
            services.generate_chat_reply(self.ticket.id, last.id)
        conversation = reply.call_args.args[0]
        self.assertEqual(len(conversation), 10)
        self.assertEqual(conversation[-1], {"sender": "user", "message": "latest"})

    def test_a_model_error_or_timeout_gets_the_fixed_reply(self):
        with mock.patch.object(FakeAIProvider, "reply", side_effect=RuntimeError("model crashed")):
            reply = services.generate_chat_reply(self.ticket.id, self.sent.id)
        self.assertEqual(reply.message, services.FALLBACK_REPLY)

        later = make_message(self.ticket, "Still there?")
        with mock.patch.object(services, "REPLY_TIMEOUT_SECONDS", 0.05):
            with mock.patch.object(FakeAIProvider, "reply", side_effect=lambda c: time.sleep(0.5) or "late"):
                reply = services.generate_chat_reply(self.ticket.id, later.id)
        self.assertEqual(reply.message, services.FALLBACK_REPLY)

    def test_no_reply_on_an_escalated_or_resolved_ticket(self):
        self.ticket.status = SupportTicket.ESCALATED
        self.ticket.save()
        self.assertIsNone(services.generate_chat_reply(self.ticket.id, self.sent.id))

    def test_replies_inline_when_the_job_queue_is_down(self):
        with mock.patch("chatbot.tasks.generate_chat_reply.delay", side_effect=ConnectionError("no Redis")):
            services._queue_reply(self.ticket.id, self.sent.id, None)
        self.assertEqual(self.ticket.messages.filter(sender="ai").get().message, FAKE_REPLY)


class GetChatConversationTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.store = self.world.store
        self.alice = make_user(self.store)
        self.older = make_ticket(user=self.alice, store=self.store, type=SupportTicket.OTHER)
        make_message(self.older, "First question")
        self.newer = make_ticket(user=self.alice, store=self.store, type=SupportTicket.OTHER)
        make_message(self.newer, "Second question")
        make_message(self.newer, "We're on it!", sender=ChatMessage.STAFF, sender_user=make_staff(self.store))
        make_ticket(user=make_user(self.store, "bob"), store=self.store)  # someone else's

    def test_lists_own_conversations_newest_first_with_the_latest_message(self):
        result = services.get_chat_conversation(self.alice)
        self.assertEqual([t["id"] for t in result["tickets"]], [self.newer.id, self.older.id])
        latest = result["tickets"][0]["latestMessage"]
        self.assertEqual((latest["sender"], latest["senderLabel"]), ("staff", "Store staff"))
        self.assertEqual(result["unreachableStoreIds"], [])

    def test_one_conversation_with_every_message_and_its_refund_status(self):
        with mock.patch.object(services, "_refund_statuses", return_value={self.newer.id: "requested"}):
            result = services.get_chat_conversation(self.alice, ticket_id=self.newer.id)
        ticket = result["ticket"]
        self.assertEqual([m["message"] for m in ticket["messages"]], ["Second question", "We're on it!"])
        self.assertEqual(ticket["refundStatus"], "requested")
        with self.assertRaises(NotFound):
            services.get_chat_conversation(make_user(self.store, "carl"), ticket_id=self.newer.id)


class ChatApiTests(TestCase):
    def setUp(self):
        cache.clear()
        self.world = make_world()
        self.alice = make_user(self.world.store)
        self.client = APIClient()
        self.client.force_authenticate(self.alice)

    def test_send_then_read_the_conversation(self):
        with self.captureOnCommitCallbacks(execute=True):
            res = self.client.post("/api/v1/chat/messages/", {"message": "Hi there"}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        ticket_id = res.data["ticket"]["id"]
        res = self.client.post("/api/v1/chat/conversations/", {"ticketId": str(ticket_id)}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual([m["sender"] for m in res.data["ticket"]["messages"]], ["user", "ai"])
        self.assertEqual(self.client.post("/api/v1/chat/messages/", {"message": " "}, format="json").status_code, 400)

    def test_guests_need_an_order(self):
        res = APIClient().post("/api/v1/chat/messages/", {"message": "Hi"}, format="json")
        self.assertEqual(res.status_code, 400)

    def test_more_than_ten_messages_a_minute_is_rejected(self):
        codes = [
            self.client.post("/api/v1/chat/messages/", {"message": f"Hi {n}"}, format="json").status_code
            for n in range(11)
        ]
        self.assertEqual(codes[-1], 429)
        self.assertEqual(set(codes[:10]), {200})
