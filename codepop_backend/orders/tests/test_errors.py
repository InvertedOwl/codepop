"""Each LLD "Errors" entry of the Order Management functions, pinned by its stable `code` (the app branches on it).

Behavior around these errors is tested in the other files; this file makes sure each one is raised, with the
right type and code, for the case the LLD names.
"""

import uuid
from datetime import date, timedelta
from unittest import mock

from django.test import TestCase, override_settings
from django.utils import timezone

from catalog.models import Drink
from common.errors import Conflict, InvalidInput, NotFound, NotPermitted
from common.testing import make_store, make_user, make_world
from orders import config, services
from orders.models import Order, OrderStatus, Payment
from orders.services import STORE_SYSTEM
from orders.tests.factories import make_in_progress_order, make_paid_order, make_ready_order, make_working_machine
from users import roles
from users.models import StaffAssignment


@override_settings(STORE_TAX_RATE=0.10, PAYMENT_PROVIDER="fake")
class OrderErrorTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.store = self.world.store
        make_working_machine(self.store)  # paying needs a store that can make drinks
        self.alice = make_user(self.store, "alice")
        self.coke = self.world.drinks["dirty_coke"]
        self.manager = make_user(self.store, "boss", role=roles.MANAGER)
        StaffAssignment(user=self.manager, store=self.store).save()

    def assertError(self, exc_type, code, fn, *args, **kwargs):
        with self.assertRaises(exc_type) as ctx:
            fn(*args, **kwargs)
        self.assertEqual(ctx.exception.code, code, ctx.exception.message)
        return ctx.exception

    def create(self, caller=None, **kw):
        args = dict(store_id=self.store.id, items=[(self.coke.id, 1)], start_method="start_button")
        args.update(kw)
        return services.create_order(caller if caller is not None else self.alice, **args)

    def finished(self, order=None):
        """The order (a new one by default), picked up. The table's checks need each status's timestamps."""
        order = order or self.create()
        at = order.created_at
        Order.objects.filter(id=order.id).update(
            status=OrderStatus.PICKED_UP, started_at=at, ready_at=at, picked_up_at=at
        )
        return order

    def paid(self, order):
        payment = services.start_card_payment(self.alice, order.id)["payment"]
        services.simulate_fake_payment(payment.processor_payment_id, "succeed")
        payment.refresh_from_db()
        return payment

    # CreateOrder

    def test_create_with_no_items(self):
        self.assertError(InvalidInput, "no_items", self.create, items=[])

    def test_create_with_an_unknown_drink(self):
        self.assertError(InvalidInput, "drink_not_found", self.create, items=[(uuid.uuid4(), 1)])

    def test_create_with_an_inactive_drink(self):
        Drink.objects.filter(id=self.coke.id).update(is_active=False)
        self.assertError(InvalidInput, "drink_not_found", self.create)

    def test_create_with_a_zero_quantity(self):
        self.assertError(InvalidInput, "quantity_invalid", self.create, items=[(self.coke.id, 0)])

    def test_create_with_an_unknown_start_method(self):
        self.assertError(InvalidInput, "start_method_invalid", self.create, start_method="teleport")

    def test_scheduled_order_without_a_ready_time(self):
        self.assertError(InvalidInput, "scheduled_time_invalid", self.create, start_method="scheduled_time")

    def test_scheduled_order_too_soon_to_make(self):
        soon = timezone.now() + timedelta(minutes=1)
        self.assertError(
            InvalidInput,
            "scheduled_time_invalid",
            self.create,
            start_method="scheduled_time",
            scheduled_ready_time=soon,
        )

    def test_start_button_order_with_a_ready_time(self):
        later = timezone.now() + timedelta(hours=2)
        self.assertError(InvalidInput, "scheduled_time_invalid", self.create, scheduled_ready_time=later)

    def test_no_free_pickup_code(self):
        with mock.patch.object(config, "PICKUP_CODE_ALPHABET", "A"), mock.patch.object(config, "PICKUP_CODE_LENGTH", 1):
            self.create()  # takes the only code, "A"
            self.assertError(Conflict, "pickup_code_exhausted", self.create)

    # CreateOrder for a remake

    def test_remake_by_a_customer_is_refused(self):
        original = self.finished()
        self.assertError(NotPermitted, "not_permitted", self.create, original_order_id=original.id)

    def test_remake_of_an_unknown_order(self):
        self.assertError(NotFound, "order_not_found", self.create, self.manager, original_order_id=uuid.uuid4())

    def test_remake_at_another_store(self):
        original = self.finished()
        other = make_store("Logan North")
        self.assertError(
            InvalidInput,
            "remake_wrong_store",
            self.create,
            self.manager,
            store_id=other.id,
            original_order_id=original.id,
        )

    def test_remake_of_an_unfinished_order(self):
        original = self.create()
        self.assertError(Conflict, "not_remakeable", self.create, self.manager, original_order_id=original.id)

    def test_order_is_remade_only_once(self):
        original = self.finished()
        remake = self.create(self.manager, original_order_id=original.id)
        self.assertError(Conflict, "already_remade", self.create, self.manager, original_order_id=original.id)
        self.finished(remake)
        self.assertError(Conflict, "already_remade", self.create, self.manager, original_order_id=remake.id)

    # UpdateOrder

    def test_items_of_a_started_order_cannot_change(self):
        order = make_in_progress_order(self.store)
        self.assertError(
            Conflict,
            "order_already_started",
            services.update_order,
            self.manager,
            order.id,
            add_items=[(self.coke.id, 1)],
        )

    def test_items_of_a_canceled_order_cannot_change(self):
        order = self.create()
        services.update_order(self.alice, order.id, status="canceled")
        self.assertError(
            Conflict, "order_canceled", services.update_order, self.alice, order.id, add_items=[(self.coke.id, 1)]
        )

    def test_items_of_a_paid_order_cannot_change(self):
        order = self.create()
        self.paid(order)
        self.assertError(
            Conflict, "order_already_paid", services.update_order, self.alice, order.id, add_items=[(self.coke.id, 1)]
        )

    def test_items_of_a_remake_cannot_change(self):
        remake = self.create(self.manager, original_order_id=self.finished().id)
        self.assertError(
            Conflict, "remake_locked", services.update_order, self.manager, remake.id, add_items=[(self.coke.id, 1)]
        )

    def test_removing_every_item(self):
        order = self.create()
        self.assertError(
            InvalidInput, "no_items", services.update_order, self.alice, order.id, remove_items=[self.coke.id]
        )

    def test_rescheduling_without_a_ready_time(self):
        order = self.create()
        self.assertError(
            InvalidInput,
            "scheduled_time_invalid",
            services.update_order,
            self.alice,
            order.id,
            start_method="scheduled_time",
        )

    def test_customer_cannot_start_an_order_that_starts_by_itself(self):
        order = self.create()
        Order.objects.filter(id=order.id).update(start_method="geolocation")
        self.assertError(
            NotPermitted, "not_start_button", services.update_order, self.alice, order.id, status="in_progress"
        )

    def test_customer_cannot_move_a_scheduled_order_forward(self):
        order = self.create()
        Order.objects.filter(id=order.id).update(status=OrderStatus.SCHEDULED)
        self.assertError(
            NotPermitted, "not_permitted", services.update_order, self.alice, order.id, status="waiting_to_start"
        )

    def test_customer_cannot_mark_their_order_picked_up(self):
        order = make_ready_order(self.store, user=self.alice)
        self.assertError(NotPermitted, "not_permitted", services.update_order, self.alice, order.id, status="picked_up")

    # StartCardPayment / ConfirmCardPayment (and the fake checkout used in development)

    def test_canceled_order_cannot_be_paid(self):
        order = self.create()
        services.update_order(self.alice, order.id, status="canceled")
        self.assertError(Conflict, "order_closed", services.start_card_payment, self.alice, order.id)

    def test_started_order_cannot_be_paid(self):
        order = make_in_progress_order(self.store)
        Order.objects.filter(id=order.id).update(user=self.alice)
        self.assertError(Conflict, "order_closed", services.start_card_payment, self.alice, order.id)

    def test_confirming_an_unknown_payment(self):
        self.assertError(NotFound, "payment_not_found", services.confirm_card_payment, "pi_unknown")

    def test_fake_checkout_for_an_unknown_payment(self):
        self.assertError(NotFound, "payment_not_found", services.simulate_fake_payment, "fake_pi_unknown", "succeed")

    def test_fake_checkout_with_an_unknown_outcome(self):
        payment = services.start_card_payment(self.alice, self.create().id)["payment"]
        self.assertError(
            InvalidInput, "outcome_invalid", services.simulate_fake_payment, payment.processor_payment_id, "explode"
        )

    # RefundPayment

    def test_only_successful_payments_are_refunded(self):
        payment = services.start_card_payment(self.alice, self.create().id)["payment"]
        self.assertEqual(payment.payment_status, Payment.PENDING)
        self.assertError(Conflict, "payment_not_successful", services.refund_payment, payment)

    def test_started_orders_are_not_refunded(self):
        order = make_paid_order(self.store, self.coke)
        Order.objects.filter(id=order.id).update(status=OrderStatus.IN_PROGRESS, started_at=timezone.now())
        payment = Payment.objects.get(order=order)
        self.assertError(Conflict, "order_already_started", services.refund_payment, payment)

    def test_nothing_left_to_refund(self):
        order = self.create()
        payment = self.paid(order)
        services.update_order(self.alice, order.id, status="canceled")  # refunds everything
        self.assertError(Conflict, "nothing_to_refund", services.refund_payment, payment)

    def test_confirming_an_unknown_refund(self):
        self.assertError(NotFound, "refund_not_found", services.confirm_processor_refund, "re_unknown")

    # VerifyPickupCode

    def test_only_the_store_system_checks_pickup_codes(self):
        for caller in (self.alice, self.manager, None):
            self.assertError(
                NotPermitted, "not_store_system", services.verify_pickup_code, caller, self.store.id, "ABC123"
            )
        with self.assertRaises(NotFound):  # the store system gets past the check
            services.verify_pickup_code(STORE_SYSTEM, self.store.id, "ABC123")

    # GetRevenueReport / GetOrderStats

    def test_revenue_report_grouped_by_an_unknown_period(self):
        today = date.today()
        self.assertError(
            InvalidInput, "group_by_invalid", services.get_revenue_report, self.manager, today, today, group_by="year"
        )

    def test_order_stats_grouped_by_an_unknown_period(self):
        today = date.today()
        self.assertError(
            InvalidInput, "group_by_invalid", services.get_order_stats, self.manager, today, today, group_by="year"
        )
