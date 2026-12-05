"""RequestRefund, GetRefundRequests and ReviewRefund."""

import uuid
from decimal import Decimal
from unittest import mock

from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from chatbot import refunds
from chatbot.models import ChatMessage, SupportTicket
from chatbot.tests.factories import make_message, make_order, make_staff, make_ticket
from common.errors import Conflict, InvalidInput, NotFound, NotPermitted
from common.models import AuditLog
from common.testing import make_store, make_user, make_world
from orders import services as orders_services
from orders.models import Order, Payment, Refund
from orders.tests.factories import make_cooler, make_working_machine
from users import roles

NOTIFY = "notifications.services.notify"


@override_settings(PAYMENT_PROVIDER="fake")
class RefundTestCase(TestCase):
    def setUp(self):
        self.world = make_world()
        self.store = self.world.store
        self.drink = self.world.drinks["dirty_coke"]
        self.alice = make_user(self.store)
        self.manager = make_staff(self.store)
        make_cooler(self.store)
        make_working_machine(self.store)

    def paid_order(self, user="alice", quantity=1):
        """An order the customer placed and paid for by card, not started yet."""
        user = self.alice if user == "alice" else user
        order = make_order(user, self.store, self.drink, quantity)
        payment = orders_services.start_card_payment(user, order.id, pickup_code=order.pickup_code)["payment"]
        orders_services.simulate_fake_payment(payment.processor_payment_id, "succeed")
        order.refresh_from_db()
        return order

    def request(self, order, caller="alice", reason="I ordered the wrong drink", **kwargs):
        caller = self.alice if caller == "alice" else caller
        return refunds.request_refund(caller, order.id, reason, **kwargs)

    def assertCode(self, error, code, call, *args, **kwargs):
        with self.assertRaises(error) as ctx:
            call(*args, **kwargs)
        self.assertEqual(ctx.exception.code, code)


class RequestRefundTests(RefundTestCase):
    def test_a_request_holds_the_order_and_tells_the_store(self):
        order = self.paid_order()
        with mock.patch(NOTIFY) as notify:
            result = self.request(order)

        refund = Refund.objects.get()
        self.assertEqual((refund.status, refund.amount, refund.payment.order), ("requested", order.total_price, order))
        self.assertEqual(result["result"], "requested")
        self.assertEqual(result["totalRequested"], order.total_price)
        self.assertEqual(
            result["refunds"],
            [{"id": refund.id, "paymentId": refund.payment_id, "amount": order.total_price, "status": "requested"}],
        )

        ticket = SupportTicket.objects.get(id=result["ticketId"])
        self.assertEqual(refund.support_ticket_id, ticket.id)
        self.assertEqual(
            (ticket.type, ticket.status, ticket.user, ticket.store, ticket.order_id),
            ("refund_request", "escalated", self.alice, self.store, order.id),
        )
        self.assertEqual(
            list(ticket.messages.values_list("sender", "message")), [("user", "I ordered the wrong drink")]
        )

        told = [call.args[0] for call in notify.call_args_list]
        self.assertIn([self.manager], told)  # the store's managers
        self.assertIn([self.alice], told)  # the customer's order update
        # On hold: the order can't start until a person reviews the request.
        self.assertCode(
            Conflict, "refund_pending", orders_services.update_order, self.alice, order.id, status="in_progress"
        )

    def test_a_guest_uses_the_pickup_code(self):
        order = self.paid_order(user=None)
        result = self.request(order, caller=None, pickup_code=order.pickup_code)
        ticket = SupportTicket.objects.get(id=result["ticketId"])
        self.assertIsNone(ticket.user)
        self.assertEqual(ticket.order_id, order.id)

    def test_only_the_person_who_placed_the_order(self):
        order = self.paid_order()
        bob = make_user(self.store, "bob")
        self.assertCode(NotFound, "order_not_found", self.request, order, caller=bob)
        self.assertCode(NotFound, "order_not_found", self.request, order, caller=self.manager)
        self.assertCode(NotFound, "order_not_found", self.request, order, caller=None, pickup_code="WRONG1")
        self.assertCode(NotFound, "order_not_found", refunds.request_refund, self.alice, uuid.uuid4(), "Why")
        self.assertEqual(Refund.objects.count(), 0)

    def test_the_chat_conversation_becomes_the_refund_request(self):
        order = self.paid_order()
        ticket = make_ticket(user=self.alice, store=self.store, order_id=order.id)
        make_message(ticket, "Can I get a refund?")
        result = self.request(order, ticket_id=ticket.id)
        ticket.refresh_from_db()
        self.assertEqual(result["ticketId"], ticket.id)
        self.assertEqual((ticket.type, ticket.status), ("refund_request", "escalated"))
        self.assertEqual(ticket.messages.count(), 2)
        self.assertEqual(SupportTicket.objects.count(), 1)

    def test_the_ticket_has_to_be_the_callers_and_open(self):
        order = self.paid_order()
        bobs = make_ticket(user=make_user(self.store, "bob"), store=self.store)
        closed = make_ticket(user=self.alice, store=self.store, status=SupportTicket.RESOLVED)
        self.assertCode(NotFound, "ticket_not_found", self.request, order, ticket_id=bobs.id)
        self.assertCode(NotFound, "ticket_not_found", self.request, order, ticket_id=uuid.uuid4())
        self.assertCode(Conflict, "ticket_resolved", self.request, order, ticket_id=closed.id)
        self.assertEqual(Refund.objects.count(), 0)

    def test_an_order_being_made_gets_a_remake_offer_instead(self):
        order = self.paid_order()
        orders_services.update_order(self.alice, order.id, status="in_progress")
        self.assertEqual(self.request(order), {"result": "remake_offered", "orderStatus": "in_progress"})
        self.assertEqual(Refund.objects.count(), 0)
        self.assertEqual(SupportTicket.objects.count(), 0)

    def test_finished_and_canceled_orders(self):
        order = self.paid_order()
        now = timezone.now()
        Order.objects.filter(id=order.id).update(status="picked_up", started_at=now, ready_at=now, picked_up_at=now)
        self.assertCode(Conflict, "order_finished", self.request, order)
        Order.objects.filter(id=order.id).update(status="thrown_out", picked_up_at=None)
        self.assertCode(Conflict, "order_finished", self.request, order)
        Order.objects.filter(id=order.id).update(status="canceled", started_at=None, ready_at=None)
        self.assertCode(Conflict, "order_canceled", self.request, order)

    def test_nothing_to_refund(self):
        unpaid = make_order(self.alice, self.store, self.drink)
        self.assertCode(Conflict, "no_successful_payment", self.request, unpaid)

        free = self.paid_order()
        Order.objects.filter(id=free.id).update(total_price=0, tax_amount=0)
        self.assertCode(Conflict, "free_remake", self.request, free)

    def test_only_one_request_at_a_time(self):
        order = self.paid_order()
        self.request(order)
        self.assertCode(Conflict, "refund_already_requested", self.request, order)
        self.assertEqual(Refund.objects.count(), 1)

    def test_the_reason_is_needed(self):
        order = self.paid_order()
        for reason in ("", "   ", None, "x" * 501):
            self.assertCode(InvalidInput, "reason_invalid", self.request, order, reason=reason)
        self.assertEqual(self.request(order, reason="x" * 500)["result"], "requested")

    def test_a_split_bill_gets_one_refund_for_each_payment(self):
        order = self.paid_order(quantity=2)
        first = order.payments.get()
        part, rest = Decimal("4.00"), order.total_price - Decimal("4.00")
        Payment.objects.filter(id=first.id).update(amount=part)
        Payment(
            order=order,
            amount=rest,
            payment_method=Payment.CARD,
            payment_status=Payment.SUCCESSFUL,
            processor_payment_id="pi_test_second",
        ).save()
        result = self.request(order)
        self.assertEqual(sorted(r["amount"] for r in result["refunds"]), sorted([part, rest]))
        self.assertEqual(result["totalRequested"], order.total_price)


class GetRefundRequestsTests(RefundTestCase):
    def setUp(self):
        super().setUp()
        self.order = self.paid_order()
        self.request(self.order, reason="Wrong drink")

    def test_a_manager_sees_the_requests_for_their_store(self):
        [entry] = refunds.get_refund_requests(self.manager)
        self.assertEqual(
            (entry["order"]["id"], entry["order"]["status"], entry["order"]["pickupCode"]),
            (self.order.id, "waiting_to_start", self.order.pickup_code),
        )
        self.assertEqual(entry["order"]["totalPrice"], self.order.total_price)
        self.assertEqual(entry["totalRequested"], self.order.total_price)
        [refund] = entry["refunds"]
        self.assertEqual(
            (refund["status"], refund["paymentMethod"], refund["amount"]), ("requested", "card", self.order.total_price)
        )
        self.assertEqual((entry["ticket"]["status"], entry["ticket"]["reason"]), ("escalated", "Wrong drink"))
        self.assertEqual([m["message"] for m in entry["ticket"]["messages"]], ["Wrong drink"])
        self.assertNotIn("alice@example.com", str(entry))  # the customer's email is never returned

    def test_the_reason_is_what_the_customer_wrote_when_asking(self):
        other = self.paid_order(user=make_user(self.store, "bob"))
        bob = other.user
        ticket = make_ticket(user=bob, store=self.store, order_id=other.id)
        make_message(ticket, "My order is taking a while")
        self.request(other, caller=bob, reason="Please refund it", ticket_id=ticket.id)
        make_message(ticket, "Thanks")
        entry = refunds.get_refund_requests(self.manager)[1]  # oldest request first
        self.assertEqual(entry["ticket"]["reason"], "Please refund it")
        self.assertEqual(len(entry["ticket"]["messages"]), 3)

    def test_only_the_callers_stores(self):
        elsewhere = make_store("Provo")
        other_manager = make_staff(elsewhere, "olive")
        self.assertEqual(refunds.get_refund_requests(other_manager), [])
        self.assertEqual(refunds.get_refund_requests(other_manager, store_id=elsewhere.id), [])
        with self.assertRaises(NotPermitted):
            refunds.get_refund_requests(other_manager, store_id=self.store.id)
        self.assertCode(NotFound, "store_not_found", refunds.get_refund_requests, self.manager, store_id=uuid.uuid4())

        boss = make_user(self.store, "boss", role=roles.SUPER_ADMIN)
        self.assertEqual(len(refunds.get_refund_requests(boss)), 1)
        self.assertEqual(len(refunds.get_refund_requests(boss, store_id=self.store.id)), 1)
        self.assertEqual(refunds.get_refund_requests(boss, store_id=elsewhere.id), [])

    def test_the_status_filter(self):
        self.assertEqual(refunds.get_refund_requests(self.manager, status="denied"), [])
        refunds.review_refund(self.manager, self.order.id, False, "It is already being prepared")
        self.assertEqual(refunds.get_refund_requests(self.manager), [])
        self.assertEqual(len(refunds.get_refund_requests(self.manager, status="denied")), 1)
        self.assertEqual(len(refunds.get_refund_requests(self.manager, status="all")), 1)
        self.assertCode(InvalidInput, "status_invalid", refunds.get_refund_requests, self.manager, status="maybe")

    def test_who_cannot_see_them(self):
        repair = make_staff(self.store, "rita", roles.REPAIR_STAFF)
        for caller in (self.alice, repair, None):
            with self.assertRaises(NotPermitted):
                refunds.get_refund_requests(caller)


class ReviewRefundTests(RefundTestCase):
    def setUp(self):
        super().setUp()
        self.order = self.paid_order()
        self.ticket_id = self.request(self.order)["ticketId"]

    def test_approving_cancels_the_order_and_refunds_it(self):
        result = refunds.review_refund(self.manager, self.order.id, True, "Sorry about that")

        refund = Refund.objects.get()
        self.assertEqual((refund.status, refund.amount), ("completed", self.order.total_price))
        self.assertIsNotNone(refund.completed_at)
        self.assertEqual(Refund.objects.count(), 1)  # the request is completed, not refunded a second time
        self.assertEqual(result["orderStatus"], "canceled")
        self.assertEqual(result["refunds"][0]["status"], "completed")
        self.assertEqual(result["ticketId"], self.ticket_id)
        self.assertEqual(
            orders_services.get_order_info(self.alice, self.order.id)["payment"]["amountRefunded"], refund.amount
        )

        ticket = SupportTicket.objects.get(id=self.ticket_id)
        self.assertEqual((ticket.status, ticket.resolved_by), ("resolved", self.manager))
        self.assertIsNotNone(ticket.resolved_at)
        last = ticket.messages.order_by("created_at", "version").last()
        self.assertEqual((last.sender, last.sender_user, last.message), ("staff", self.manager, "Sorry about that"))
        entry = AuditLog.objects.get(action="refund approved")
        self.assertEqual((entry.entity_id, entry.details["amount"]), (refund.id, str(refund.amount)))

    def test_approving_needs_no_notes(self):
        refunds.review_refund(self.manager, self.order.id, True)
        self.assertEqual(Refund.objects.get().status, "completed")
        self.assertEqual(ChatMessage.objects.filter(sender="staff").count(), 0)

    def test_denying_lets_the_order_go_ahead(self):
        with mock.patch(NOTIFY) as notify:
            result = refunds.review_refund(self.manager, self.order.id, False, "It is already being prepared")
        self.assertEqual(Refund.objects.get().status, "denied")
        self.assertEqual(result["orderStatus"], "waiting_to_start")
        self.assertEqual(SupportTicket.objects.get(id=self.ticket_id).status, "resolved")
        self.assertTrue(AuditLog.objects.filter(action="refund denied").exists())
        self.assertEqual([call.args[0] for call in notify.call_args_list], [[self.alice]])
        # The hold is lifted.
        started = orders_services.update_order(self.alice, self.order.id, status="in_progress")
        self.assertEqual(started["status"], "in_progress")

    def test_denying_needs_notes(self):
        for notes in (None, "", "   "):
            self.assertCode(
                InvalidInput, "notes_required", refunds.review_refund, self.manager, self.order.id, False, notes
            )
        self.assertCode(
            InvalidInput, "notes_too_long", refunds.review_refund, self.manager, self.order.id, True, "x" * 501
        )
        self.assertEqual(Refund.objects.get().status, "requested")

    def test_a_denied_order_can_be_asked_about_again(self):
        refunds.review_refund(self.manager, self.order.id, False, "Not this time")
        self.assertEqual(self.request(self.order)["result"], "requested")
        self.assertEqual(sorted(Refund.objects.values_list("status", flat=True)), ["denied", "requested"])

    def test_nothing_waiting(self):
        refunds.review_refund(self.manager, self.order.id, True)
        self.assertCode(Conflict, "no_refund_waiting", refunds.review_refund, self.manager, self.order.id, True)
        other = self.paid_order(user=make_user(self.store, "bob"))
        self.assertCode(Conflict, "no_refund_waiting", refunds.review_refund, self.manager, other.id, True)

    def test_an_order_that_already_started_is_denied_automatically(self):
        Order.objects.filter(id=self.order.id).update(status="in_progress", started_at=timezone.now())
        self.assertCode(Conflict, "order_already_started", refunds.review_refund, self.manager, self.order.id, True)
        self.assertEqual(Refund.objects.get().status, "denied")
        ticket = SupportTicket.objects.get(id=self.ticket_id)
        self.assertEqual((ticket.status, ticket.resolved_by), ("resolved", None))
        self.assertEqual(ticket.messages.order_by("created_at", "version").last().sender, "ai")
        self.assertEqual(Order.objects.get(id=self.order.id).status, "in_progress")

    def test_who_can_review(self):
        other_manager = make_staff(make_store("Provo"), "olive")
        self.assertCode(NotFound, "order_not_found", refunds.review_refund, other_manager, self.order.id, True)
        self.assertCode(NotFound, "order_not_found", refunds.review_refund, self.manager, uuid.uuid4(), True)
        repair = make_staff(self.store, "rita", roles.REPAIR_STAFF)
        for caller in (self.alice, repair, None):
            with self.assertRaises(NotPermitted):
                refunds.review_refund(caller, self.order.id, True)
        self.assertEqual(Refund.objects.get().status, "requested")

        admin = make_staff(self.store, "ada", roles.ADMIN)
        refunds.review_refund(admin, self.order.id, True)
        self.assertEqual(Refund.objects.get().status, "completed")

    def test_a_super_admin_can_review(self):
        boss = make_user(self.store, "boss", role=roles.SUPER_ADMIN)
        result = refunds.review_refund(boss, self.order.id, True)
        self.assertEqual(result["orderStatus"], "canceled")


class RefundApiTests(RefundTestCase):
    URL = "/api/v1/refunds/requests/"

    def client_for(self, user=None):
        client = APIClient()
        if user is not None:
            client.force_authenticate(user)
        return client

    def test_request_list_and_review(self):
        order = self.paid_order()
        body = {"orderId": str(order.id), "reason": "Wrong drink"}
        res = self.client_for(self.alice).post(self.URL, body, format="json")
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual((res.data["result"], res.data["totalRequested"]), ("requested", order.total_price))

        manager = self.client_for(self.manager)
        res = manager.get(self.URL, {"storeId": str(self.store.id)})
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual([r["order"]["id"] for r in res.data["requests"]], [order.id])
        self.assertEqual(res.data["requests"][0]["ticket"]["reason"], "Wrong drink")

        review = f"{self.URL}{order.id}/review/"
        self.assertEqual(manager.post(review, {}, format="json").status_code, 400)  # approve is required
        self.assertEqual(manager.post(review, {"approve": False}, format="json").status_code, 400)  # notes to deny
        res = manager.post(review, {"approve": True, "notes": "Sorry about that"}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual((res.data["orderStatus"], res.data["refunds"][0]["status"]), ("canceled", "completed"))
        self.assertEqual(manager.get(self.URL).data["requests"], [])
        self.assertEqual(len(manager.get(self.URL, {"status": "completed"}).data["requests"]), 1)
        self.assertEqual(manager.get(self.URL, {"status": "maybe"}).status_code, 400)

    def test_a_guest_sends_the_pickup_code(self):
        order = self.paid_order(user=None)
        body = {"orderId": str(order.id), "reason": "Changed my mind"}
        guest = self.client_for()
        self.assertEqual(guest.post(self.URL, body, format="json").status_code, 404)
        res = guest.post(self.URL, {**body, "pickupCode": order.pickup_code}, format="json")
        self.assertEqual(res.status_code, 201, res.data)

    def test_an_order_being_made_answers_with_a_remake_offer(self):
        order = self.paid_order()
        orders_services.update_order(self.alice, order.id, status="in_progress")
        res = self.client_for(self.alice).post(
            self.URL, {"orderId": str(order.id), "reason": "Too slow"}, format="json"
        )
        self.assertEqual((res.status_code, res.data), (200, {"result": "remake_offered", "orderStatus": "in_progress"}))

    def test_who_can_use_the_staff_routes(self):
        order = self.paid_order()
        self.request(order)
        review = f"{self.URL}{order.id}/review/"
        self.assertEqual(self.client_for().get(self.URL).status_code, 401)
        self.assertEqual(self.client_for().post(review, {"approve": True}, format="json").status_code, 401)
        self.assertEqual(self.client_for(self.alice).get(self.URL).status_code, 403)
        self.assertEqual(self.client_for(self.alice).post(review, {"approve": True}, format="json").status_code, 403)
