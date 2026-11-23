"""AdvanceScheduledOrders and the make-time estimate (LLD Order completion service)."""

from datetime import timedelta
from unittest import mock

from django.test import TestCase
from django.utils import timezone

from catalog.models import Inventory
from common.testing import make_store, make_user, make_world
from orders import config, services, tasks
from orders.models import Order, Payment, Refund
from orders.tests.factories import (
    make_cooler,
    make_in_progress_order,
    make_paid_order,
    make_scheduled_order,
    make_working_machine,
)
from users import roles
from users.models import StaffAssignment

NO_HISTORY_MAKE_TIME = config.prep_time(1)


class AdvanceScheduledOrdersTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.store = self.world.store
        self.drink = self.world.drinks["dirty_coke"]
        self.now = timezone.now()
        make_cooler(self.store)
        make_working_machine(self.store)

    def scheduled(self, minutes_until_start, **kw):
        """An order whose start time (ready time minus the make time) is `minutes_until_start` away."""
        ready_at = self.now + timedelta(minutes=minutes_until_start) + NO_HISTORY_MAKE_TIME
        return make_scheduled_order(self.store, self.drink, ready_at, **kw)

    def advance(self):
        with mock.patch.object(services.notifications, "notify") as notify:
            result = services.advance_scheduled_orders(self.store.id, now=self.now)
        return result, notify

    def status(self, order):
        order.refresh_from_db()
        return order.status

    def manager(self):
        boss = make_user(self.store, "boss", role=roles.MANAGER)
        StaffAssignment(user=boss, store=self.store).save()
        return boss

    def test_far_off_orders_are_left_alone(self):
        order = self.scheduled(16)
        result, notify = self.advance()
        self.assertEqual(result, {"waitingOrderIds": [], "startedOrderIds": [], "canceledOrderIds": []})
        self.assertEqual(self.status(order), "scheduled")

    def test_moves_to_waiting_within_15_minutes_of_the_start_time(self):
        order = self.scheduled(15)
        result, _ = self.advance()
        self.assertEqual((result["waitingOrderIds"], result["startedOrderIds"]), ([order.id], []))
        self.assertEqual(self.status(order), "waiting_to_start")

    def test_starts_a_paid_order_when_its_start_time_arrives(self):
        order = self.scheduled(0)
        result, _ = self.advance()
        self.assertEqual((result["waitingOrderIds"], result["startedOrderIds"]), ([order.id], [order.id]))
        self.assertEqual(self.status(order), "in_progress")
        coke = Inventory.objects.get(store=self.store, ingredient=self.world.ingredients["coke"])
        self.assertLess(coke.quantity, 100)  # stock is used through UpdateOrder

    def test_unpaid_order_asks_the_customer_to_pay_once(self):
        alice = make_user(self.store, "alice")
        order = self.scheduled(-1, status="waiting_to_start", paid=False, user=alice)
        result, notify = self.advance()
        self.assertEqual(result["startedOrderIds"], [])
        self.assertEqual(notify.call_args.args[0], [alice])
        self.assertIn("isn't paid", notify.call_args.args[2])
        self.assertEqual(self.status(order), "waiting_to_start")
        with mock.patch.object(services.notifications, "recently_notified", return_value=True):
            _, notify = self.advance()
        notify.assert_not_called()

    def test_unpaid_order_is_canceled_30_minutes_after_its_ready_time(self):
        order = self.scheduled(-30 - NO_HISTORY_MAKE_TIME.total_seconds() / 60, status="waiting_to_start", paid=False)
        result, _ = self.advance()
        self.assertEqual(result["canceledOrderIds"], [order.id])
        self.assertEqual(self.status(order), "canceled")

    def test_store_problem_tells_the_managers_once_and_retries(self):
        boss = self.manager()
        make_in_progress_order(self.store)  # takes the only free cooler
        order = self.scheduled(0, status="waiting_to_start")
        result, notify = self.advance()
        self.assertEqual(result["startedOrderIds"], [])
        self.assertEqual(self.status(order), "waiting_to_start")  # tried again next run
        recipients, kind, message = notify.call_args.args
        self.assertEqual((recipients, kind), ([boss], "other"))
        self.assertIn("pickup coolers are full", message)
        with mock.patch.object(services.notifications, "recently_notified", return_value=True):
            _, notify = self.advance()
        notify.assert_not_called()

    def test_store_problem_without_managers_sends_nothing(self):
        make_in_progress_order(self.store)
        self.scheduled(0, status="waiting_to_start")
        _, notify = self.advance()
        notify.assert_not_called()

    def test_refund_under_review_waits_quietly(self):
        order = self.scheduled(0, status="waiting_to_start")
        Refund(payment=Payment.objects.get(order=order), amount="1.00", status=Refund.REQUESTED).save()
        with self.assertNoLogs("codepop.orders"):
            result, notify = self.advance()
        self.assertEqual(result["startedOrderIds"], [])
        notify.assert_not_called()

    def test_only_this_stores_scheduled_orders(self):
        other = make_store("Logan North", self.store.region)
        ready_at = self.now + NO_HISTORY_MAKE_TIME
        elsewhere = make_scheduled_order(other, self.drink, ready_at)
        button = make_paid_order(self.store, self.drink)
        self.advance()
        self.assertEqual((self.status(elsewhere), self.status(button)), ("scheduled", "waiting_to_start"))

    def test_task_runs_for_this_nodes_store(self):
        order = self.scheduled(0)
        with mock.patch.object(services.notifications, "notify"):
            result = tasks.advance_scheduled_orders.delay().get()
        self.assertEqual(result["startedOrderIds"], [str(order.id)])


class EstimatedMakeTimeTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.store = self.world.store

    def finished(self, minutes, code):
        started = timezone.now() - timedelta(hours=1)
        Order(
            store=self.store,
            status="picked_up",
            start_method="start_button",
            pickup_code=code,
            total_price=5,
            created_at=started,
            started_at=started,
            ready_at=started + timedelta(minutes=minutes),
            picked_up_at=started + timedelta(minutes=minutes),
        ).save()

    def test_no_history_uses_the_default_prep_time(self):
        self.assertEqual(services.estimated_make_time(self.store.id), NO_HISTORY_MAKE_TIME)

    def test_average_make_time_times_orders_in_progress_plus_one(self):
        self.finished(4, "DONE01")
        self.finished(8, "DONE02")
        make_in_progress_order(self.store)
        self.assertEqual(services.estimated_make_time(self.store.id), timedelta(minutes=12))  # 6 min x (1 + 1)
