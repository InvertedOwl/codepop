"""RequestRemake and its API route."""

import uuid
from datetime import timedelta
from decimal import Decimal
from unittest import mock

from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from catalog.models import Inventory
from chatbot import remakes
from chatbot.models import SupportTicket
from chatbot.tests.factories import make_message, make_order, make_staff, make_ticket
from common.errors import Conflict, InvalidInput, NotFound, NotPermitted
from common.models import AuditLog
from common.testing import make_store, make_user, make_world
from orders import services as orders_services
from orders.models import Order
from orders.tests.factories import make_cooler, make_working_machine

NOTIFY = "notifications.services.notify"


@override_settings(PAYMENT_PROVIDER="fake")
class RemakeTestCase(TestCase):
    def setUp(self):
        self.world = make_world()
        self.store = self.world.store
        self.drink = self.world.drinks["dirty_coke"]
        self.alice = make_user(self.store)
        self.manager = make_staff(self.store)
        make_cooler(self.store)
        make_working_machine(self.store)

    def picked_up_order(self, user="alice", hours_ago=1, items=None):
        """An order the customer picked up `hours_ago` hours ago."""
        user = self.alice if user == "alice" else user
        if items is None:
            order = make_order(user, self.store, self.drink)
        else:
            order = orders_services.create_order(user, store_id=self.store.id, items=items, start_method="start_button")
        when = timezone.now() - timedelta(hours=hours_ago)
        Order.objects.filter(id=order.id).update(
            status="picked_up",
            created_at=when - timedelta(minutes=10),
            started_at=when,
            ready_at=when,
            picked_up_at=when,
        )
        order.refresh_from_db()
        return order

    def remake(self, order, caller="alice", reason="It was flat", **kwargs):
        caller = self.alice if caller == "alice" else caller
        return remakes.request_remake(caller, order.id, reason, **kwargs)

    def assertCode(self, error, code, call, *args, **kwargs):
        with self.assertRaises(error) as ctx:
            call(*args, **kwargs)
        self.assertEqual(ctx.exception.code, code)


class RequestRemakeTests(RemakeTestCase):
    def test_a_picked_up_order_is_made_again_for_free(self):
        order = self.picked_up_order()
        result = self.remake(order)

        new = Order.objects.get(original_order=order)
        self.assertEqual(result["result"], "created")
        self.assertEqual(result["order"]["id"], new.id)
        self.assertEqual(result["order"]["pickupCode"], new.pickup_code)
        self.assertEqual(
            (new.user, new.store, new.total_price, new.status), (self.alice, self.store, 0, "waiting_to_start")
        )
        self.assertEqual(
            [(i.drink, i.quantity, i.unit_price) for i in new.items.all()], [(self.drink, 1, Decimal("0"))]
        )
        self.assertIsNone(result["estimatedReadyTime"])
        self.assertGreater(result["estimatedSecondsAfterStart"], 0)

        ticket = SupportTicket.objects.get(id=result["ticketId"])
        self.assertEqual(
            (ticket.type, ticket.status, ticket.resolved_by, ticket.user, ticket.order_id, ticket.store),
            ("remake_request", "resolved", None, self.alice, order.id, self.store),  # resolved by the system
        )
        self.assertEqual(list(ticket.messages.values_list("sender", "message")), [("user", "It was flat")])
        entry = AuditLog.objects.get(action="remake created")
        self.assertEqual(entry.details, {"originalOrderId": str(order.id), "remakeOrderId": str(new.id)})
        # A free remake is paid in full, so the customer can start it.
        self.assertEqual(
            orders_services.update_order(self.alice, new.id, status="in_progress")["status"], "in_progress"
        )

    def test_only_the_chosen_drinks_are_remade(self):
        sprite = self.world.drinks["cherry_sprite"]
        order = self.picked_up_order(items=[(self.drink.id, 2), (sprite.id, 1)])
        chosen = order.items.get(drink=self.drink)
        self.remake(order, order_item_ids=[chosen.id])
        new = Order.objects.get(original_order=order)
        self.assertEqual([(i.drink, i.quantity) for i in new.items.all()], [(self.drink, 2)])

    def test_a_drink_from_another_order_is_refused(self):
        order = self.picked_up_order()
        other = self.picked_up_order(user=make_user(self.store, "bob"))
        for ids in ([other.items.get().id], [uuid.uuid4()], ["nope"]):
            self.assertCode(InvalidInput, "item_not_in_order", self.remake, order, order_item_ids=ids)
        self.assertFalse(Order.objects.filter(original_order=order).exists())

    def test_a_guest_uses_the_pickup_code(self):
        order = self.picked_up_order(user=None)
        self.assertCode(NotFound, "order_not_found", self.remake, order, caller=None)
        result = self.remake(order, caller=None, pickup_code=order.pickup_code)
        new = Order.objects.get(original_order=order)
        self.assertIsNone(new.user)
        self.assertIsNone(SupportTicket.objects.get(id=result["ticketId"]).user)

    def test_store_staff_can_ask_for_a_customer(self):
        order = self.picked_up_order()
        result = self.remake(order, caller=self.manager, reason="Customer said it was warm")
        self.assertEqual(Order.objects.get(original_order=order).user, self.alice)
        ticket = SupportTicket.objects.get(id=result["ticketId"])
        self.assertEqual(ticket.user, self.alice)
        message = ticket.messages.get()
        self.assertEqual((message.sender, message.sender_user), ("staff", self.manager))

    def test_who_cannot_ask(self):
        order = self.picked_up_order()
        bob = make_user(self.store, "bob")
        other_manager = make_staff(make_store("Provo"), "olive")
        for caller in (bob, other_manager, None):
            self.assertCode(NotFound, "order_not_found", self.remake, order, caller=caller)
        self.assertCode(NotFound, "order_not_found", self.remake, order, caller=None, pickup_code="WRONG1")
        self.assertCode(NotFound, "order_not_found", remakes.request_remake, self.alice, uuid.uuid4(), "Why")
        self.assertFalse(Order.objects.filter(original_order=order).exists())

    def test_customers_still_cannot_create_a_remake_order_directly(self):
        order = self.picked_up_order()
        with self.assertRaises(NotPermitted):
            orders_services.create_order(
                self.alice,
                store_id=self.store.id,
                items=[(self.drink.id, 1)],
                start_method="start_button",
                original_order_id=order.id,
            )

    def test_an_order_that_has_not_started_gets_a_refund_offer_instead(self):
        order = make_order(self.alice, self.store, self.drink)
        self.assertEqual(self.remake(order), {"result": "refund_offered", "orderStatus": "waiting_to_start"})
        self.assertEqual(SupportTicket.objects.count(), 0)

    def test_orders_that_are_not_picked_up(self):
        order = self.picked_up_order()
        now = timezone.now()
        Order.objects.filter(id=order.id).update(status="in_progress", ready_at=None, picked_up_at=None)
        self.assertCode(Conflict, "not_picked_up", self.remake, order)
        Order.objects.filter(id=order.id).update(status="thrown_out", ready_at=now)
        self.assertCode(Conflict, "not_picked_up", self.remake, order)
        Order.objects.filter(id=order.id).update(status="canceled", started_at=None, ready_at=None)
        self.assertCode(Conflict, "order_canceled", self.remake, order)
        self.assertEqual(SupportTicket.objects.count(), 0)  # nothing for staff to do

    def test_too_late_goes_to_a_person(self):
        order = self.picked_up_order(hours_ago=25)
        with mock.patch(NOTIFY) as notify:
            self.assertCode(Conflict, "remake_window_passed", self.remake, order)
        self.assertFalse(Order.objects.filter(original_order=order).exists())
        ticket = SupportTicket.objects.get()
        self.assertEqual((ticket.type, ticket.status, ticket.order_id), ("remake_request", "escalated", order.id))
        self.assertEqual(ticket.messages.get().message, "It was flat")
        self.assertEqual([call.args[0] for call in notify.call_args_list], [[self.manager]])

    def test_an_order_is_remade_only_once(self):
        order = self.picked_up_order()
        self.remake(order)
        self.assertCode(Conflict, "already_remade", self.remake, order)
        self.assertEqual(Order.objects.filter(original_order=order).count(), 1)

        again = Order.objects.get(original_order=order)
        now = timezone.now()
        Order.objects.filter(id=again.id).update(status="picked_up", started_at=now, ready_at=now, picked_up_at=now)
        self.assertCode(Conflict, "is_a_remake", self.remake, again)
        self.assertEqual(SupportTicket.objects.filter(status="escalated").count(), 2)

    def test_staff_are_not_sent_to_themselves(self):
        order = self.picked_up_order(hours_ago=25)
        with mock.patch(NOTIFY) as notify:
            self.assertCode(Conflict, "remake_window_passed", self.remake, order, caller=self.manager)
        self.assertEqual(SupportTicket.objects.count(), 0)
        notify.assert_not_called()

    def test_the_chat_conversation_becomes_the_remake_request(self):
        order = self.picked_up_order()
        ticket = make_ticket(user=self.alice, store=self.store, order_id=order.id)
        make_message(ticket, "Can you remake my drink?")
        result = self.remake(order, ticket_id=ticket.id)
        ticket.refresh_from_db()
        self.assertEqual(result["ticketId"], ticket.id)
        self.assertEqual((ticket.type, ticket.status), ("remake_request", "resolved"))
        self.assertEqual(ticket.messages.count(), 2)

        closed = make_ticket(user=self.alice, store=self.store, status=SupportTicket.RESOLVED)
        other = self.picked_up_order(user=make_user(self.store, "bob"))
        self.assertCode(NotFound, "ticket_not_found", self.remake, other, caller=other.user, ticket_id=closed.id)
        self.assertFalse(Order.objects.filter(original_order=other).exists())  # nothing is made without the ticket

    def test_the_reason_is_needed(self):
        order = self.picked_up_order()
        for reason in ("", "  ", None, "x" * 501):
            self.assertCode(InvalidInput, "reason_invalid", self.remake, order, reason=reason)

    def test_a_scheduled_remake_gives_its_ready_time(self):
        order = self.picked_up_order()
        ready = timezone.now() + timedelta(hours=3)
        result = self.remake(order, start_method="scheduled_time", scheduled_ready_time=ready)
        self.assertEqual((result["estimatedReadyTime"], result["estimatedSecondsAfterStart"]), (ready, None))
        self.assertEqual(Order.objects.get(original_order=order).status, "scheduled")

    def test_errors_from_creating_the_order_stop_the_remake(self):
        order = self.picked_up_order()
        Inventory.objects.filter(store=self.store).update(quantity=0)
        self.assertCode(Conflict, "ingredient_out_of_stock", self.remake, order)
        self.assertEqual(SupportTicket.objects.count(), 0)
        self.assertFalse(Order.objects.filter(original_order=order).exists())


class RemakeApiTests(RemakeTestCase):
    URL = "/api/v1/remakes/"

    def client_for(self, user=None):
        client = APIClient()
        if user is not None:
            client.force_authenticate(user)
        return client

    def test_request_a_remake(self):
        order = self.picked_up_order()
        body = {"orderId": str(order.id), "reason": "It was flat"}
        res = self.client_for(self.alice).post(self.URL, body, format="json")
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual((res.data["result"], res.data["order"]["totalPrice"]), ("created", 0))
        self.assertEqual(res.data["order"]["originalOrderId"], order.id)
        self.assertEqual(self.client_for(self.alice).post(self.URL, body, format="json").status_code, 409)
        self.assertEqual(
            self.client_for(self.alice).post(self.URL, {"orderId": str(order.id)}, format="json").status_code, 400
        )

    def test_a_guest_and_an_order_that_has_not_started(self):
        order = self.picked_up_order(user=None)
        body = {"orderId": str(order.id), "reason": "It was flat"}
        self.assertEqual(self.client_for().post(self.URL, body, format="json").status_code, 404)
        res = self.client_for().post(self.URL, {**body, "pickupCode": order.pickup_code}, format="json")
        self.assertEqual(res.status_code, 201, res.data)

        waiting = make_order(self.alice, self.store, self.drink)
        res = self.client_for(self.alice).post(self.URL, {"orderId": str(waiting.id), "reason": "Hm"}, format="json")
        self.assertEqual(
            (res.status_code, res.data), (200, {"result": "refund_offered", "orderStatus": "waiting_to_start"})
        )
