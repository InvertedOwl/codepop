"""UpdateOrder with pickup coolers: the start checks, `ready`, `picked_up`, and `thrown_out`."""

from datetime import timedelta
from unittest import mock

from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from common.errors import Conflict, InvalidInput, NotFound, NotPermitted
from common.testing import make_store, make_user, make_world
from orders import services, tasks
from orders.models import Order, OrderItem, PickupCooler, QRCode
from orders.services import STORE_SYSTEM, update_order, verify_pickup_code
from orders.tests.factories import make_cooler, make_in_progress_order, make_paid_order, make_working_machine
from users import roles
from users.models import StaffAssignment


class StartNeedsAFreeCoolerTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.store = self.world.store
        make_working_machine(self.store)
        self.order = make_paid_order(self.store, self.world.drinks["dirty_coke"])

    def start(self):
        return update_order(STORE_SYSTEM, self.order.id, status="in_progress")

    def assertStartRefused(self, code):  # noqa: N802
        with self.assertRaises(Conflict) as ctx:
            self.start()
        self.assertEqual(ctx.exception.code, code)
        self.order.refresh_from_db()
        self.assertEqual((self.order.status, self.order.started_at), ("waiting_to_start", None))

    def test_starts_when_a_cooler_is_free(self):
        make_cooler(self.store)
        self.assertEqual(self.start()["status"], "in_progress")

    def test_refused_without_coolers(self):
        self.assertStartRefused("no_free_cooler")

    def test_each_order_in_progress_holds_a_free_cooler(self):
        make_cooler(self.store)
        make_in_progress_order(self.store)
        self.assertStartRefused("no_free_cooler")

    def test_inactive_and_out_of_service_coolers_do_not_count(self):
        make_cooler(self.store, 1, is_active=False)
        make_cooler(self.store, 2, status="out_of_service")
        self.assertStartRefused("no_free_cooler")

    def test_another_stores_coolers_do_not_count(self):
        make_cooler(make_store("Logan North", self.store.region))
        self.assertStartRefused("no_free_cooler")

    def test_refused_when_no_machine_can_fill_orders(self):
        make_cooler(self.store)
        with mock.patch.object(services, "store_can_fill_orders", return_value=False):
            self.assertStartRefused("no_machine_available")


class CoolerTransitionTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.store = self.world.store
        self.cooler = make_cooler(self.store, 3)
        self.order = make_in_progress_order(self.store)

    def ready(self, caller=STORE_SYSTEM, cooler_id=None):
        return update_order(caller, self.order.id, status="ready", cooler_id=cooler_id or self.cooler.id)

    def assertRefused(self, exc, code, **kw):  # noqa: N802
        with self.assertRaises(exc) as ctx:
            update_order(STORE_SYSTEM, self.order.id, **kw)
        self.assertEqual(ctx.exception.code, code)

    def test_ready_places_the_order_in_the_cooler(self):
        with mock.patch.object(services.notifications, "notify") as notify:
            result = self.ready()
        self.assertEqual((result["status"], result["coolerId"], result["coolerNumber"]), ("ready", self.cooler.id, 3))
        self.order.refresh_from_db()
        self.cooler.refresh_from_db()
        self.assertIsNotNone(self.order.ready_at)
        self.assertEqual((self.cooler.status, self.cooler.current_order), ("in_use", self.order))
        self.assertEqual(self.cooler.occupied_since, self.order.ready_at)
        # The pickup Notification carries the QR code and names the cooler.
        self.assertIn("cooler 3", notify.call_args.args[2])
        self.assertEqual(notify.call_args.kwargs["order"], self.order)
        self.assertIn("qr_code", notify.call_args.kwargs)

    def test_ready_needs_a_cooler(self):
        self.assertRefused(InvalidInput, "cooler_required", status="ready")

    def test_cooler_only_with_ready(self):
        self.assertRefused(InvalidInput, "cooler_without_ready", cooler_id=self.cooler.id)

    def test_cooler_at_another_store_is_not_found(self):
        other = make_cooler(make_store("Logan North", self.store.region))
        self.assertRefused(NotFound, "cooler_not_found", status="ready", cooler_id=other.id)

    def test_inactive_cooler_is_not_found(self):
        PickupCooler.objects.filter(id=self.cooler.id).update(is_active=False)
        self.assertRefused(NotFound, "cooler_not_found", status="ready", cooler_id=self.cooler.id)

    def test_cooler_in_use_is_refused(self):
        self.ready()
        second = make_in_progress_order(self.store, pickup_code="PROG34")
        with self.assertRaises(Conflict) as ctx:
            update_order(STORE_SYSTEM, second.id, status="ready", cooler_id=self.cooler.id)
        self.assertEqual(ctx.exception.code, "cooler_in_use")

    def test_out_of_service_cooler_is_refused(self):
        PickupCooler.objects.filter(id=self.cooler.id).update(status="out_of_service")
        self.assertRefused(Conflict, "cooler_in_use", status="ready", cooler_id=self.cooler.id)

    def test_only_an_order_in_progress_can_become_ready(self):
        Order.objects.filter(id=self.order.id).update(status="waiting_to_start", started_at=None)
        self.assertRefused(Conflict, "status_change_not_allowed", status="ready", cooler_id=self.cooler.id)

    def test_picked_up_frees_the_cooler_and_keeps_its_id(self):
        self.ready()
        result = update_order(STORE_SYSTEM, self.order.id, status="picked_up")
        self.assertEqual((result["status"], result["coolerId"]), ("picked_up", self.cooler.id))
        self.assertIsNotNone(result["pickedUpAt"])
        self.cooler.refresh_from_db()
        self.assertEqual(
            (self.cooler.status, self.cooler.current_order, self.cooler.occupied_since), ("empty", None, None)
        )

    def test_thrown_out_frees_the_cooler(self):
        self.ready()
        result = update_order(STORE_SYSTEM, self.order.id, status="thrown_out")
        self.assertEqual((result["status"], result["pickedUpAt"]), ("thrown_out", None))
        self.cooler.refresh_from_db()
        self.assertEqual(self.cooler.status, "empty")

    def test_finished_orders_cannot_move_again(self):
        self.ready()
        update_order(STORE_SYSTEM, self.order.id, status="picked_up")
        self.assertRefused(Conflict, "status_change_not_allowed", status="thrown_out")

    def test_customer_cannot_mark_ready_or_picked_up(self):
        alice = make_user(self.store, "alice")
        Order.objects.filter(id=self.order.id).update(user=alice)
        with self.assertRaises(NotPermitted):
            self.ready(caller=alice)
        self.ready()
        with self.assertRaises(NotPermitted):
            update_order(alice, self.order.id, status="picked_up")


class CoolerApiTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.store = self.world.store
        self.cooler = make_cooler(self.store)
        self.order = make_in_progress_order(self.store)

    def patch(self, user, body):
        client = APIClient()
        client.force_authenticate(user)
        return client.patch(f"/api/v1/orders/{self.order.id}/", body, format="json")

    def staff(self, username, role, store):
        user = make_user(store, username, role=role)
        StaffAssignment(user=user, store=store).save()
        return user

    def test_manager_marks_ready_then_picked_up(self):
        manager = self.staff("boss", roles.MANAGER, self.store)
        res = self.patch(manager, {"status": "ready", "coolerId": str(self.cooler.id)})
        self.assertEqual((res.status_code, res.data["status"], res.data["coolerNumber"]), (200, "ready", 1), res.data)
        res = self.patch(manager, {"status": "picked_up"})
        self.assertEqual((res.status_code, res.data["status"]), (200, "picked_up"), res.data)

    def test_other_store_manager_and_repair_staff_get_not_found(self):
        other_store = make_store("Logan North", self.store.region)
        for user in (
            self.staff("elsewhere", roles.MANAGER, other_store),
            self.staff("fixit", roles.REPAIR_STAFF, self.store),
        ):
            res = self.patch(user, {"status": "ready", "coolerId": str(self.cooler.id)})
            self.assertEqual(res.status_code, 404, (user.username, res.data))
        self.cooler.refresh_from_db()
        self.assertEqual(self.cooler.status, "empty")

    def test_super_admin_may_only_cancel(self):
        boss = make_user(self.store, "root", role=roles.SUPER_ADMIN)
        res = self.patch(boss, {"status": "ready", "coolerId": str(self.cooler.id)})
        self.assertEqual((res.status_code, res.data["error"]["code"]), (403, "super_admin_cancel_only"))
        self.order = Order(
            store=self.store,
            status="waiting_to_start",
            start_method="start_button",
            pickup_code="WAIT77",
            total_price=5,
        )
        self.order.save()
        res = self.patch(boss, {"status": "canceled"})
        self.assertEqual((res.status_code, res.data["status"]), (200, "canceled"), res.data)


class VerifyPickupCodeTests(TestCase):
    def setUp(self):
        cache.clear()
        self.world = make_world()
        self.store = self.world.store
        self.cooler = make_cooler(self.store, 2)
        self.order = make_in_progress_order(self.store, pickup_code="PICK23")
        OrderItem(order=self.order, drink=self.world.drinks["dirty_coke"], quantity=2, unit_price="3.50").save()
        QRCode(order=self.order, qr_code_data="signed", expiration_time=timezone.now() + timedelta(days=1)).save()
        update_order(STORE_SYSTEM, self.order.id, status="ready", cooler_id=self.cooler.id)

    def verify(self, code="PICK23", store=None, caller=STORE_SYSTEM):
        return verify_pickup_code(caller, (store or self.store).id, code)

    def assertWrongCode(self, code, store=None):  # noqa: N802
        with self.assertRaises(NotFound) as ctx:
            self.verify(code, store)
        self.assertEqual(ctx.exception.code, "pickup_code_invalid")

    def test_right_code_picks_up_and_unlocks_the_cooler(self):
        result = self.verify(" pick23 ")  # typed codes are trimmed and upper-cased
        self.assertEqual(
            (result["orderId"], result["coolerId"], result["coolerNumber"]), (self.order.id, self.cooler.id, 2)
        )
        self.assertEqual(result["items"][0]["quantity"], 2)
        self.order.refresh_from_db()
        self.cooler.refresh_from_db()
        self.assertEqual(self.order.status, "picked_up")
        self.assertIsNotNone(self.order.qr_code.used_at)
        self.assertEqual(self.cooler.status, "empty")

    def test_unknown_and_not_ready_codes_get_the_same_error(self):
        self.assertWrongCode("NOPE99")
        waiting = make_paid_order(self.store, self.world.drinks["dirty_coke"], pickup_code="WAIT45")
        self.assertWrongCode(waiting.pickup_code)

    def test_code_from_another_store_is_wrong(self):
        self.assertWrongCode("PICK23", store=make_store("Logan North", self.store.region))

    def test_code_works_only_once(self):
        self.verify()
        self.assertWrongCode("PICK23")

    def test_only_the_store_system_may_check_codes(self):
        manager = make_user(self.store, "boss", role=roles.MANAGER)
        with self.assertRaises(NotPermitted):
            self.verify(caller=manager)
        with self.assertRaises(NotPermitted):
            self.verify(caller=None)

    def test_five_wrong_codes_lock_the_touchscreen(self):
        for _ in range(4):
            self.assertWrongCode("NOPE99")
        self.assertWrongCode("NOPE99")  # the fifth locks it
        with self.assertRaises(NotPermitted) as ctx:
            self.verify()  # even the right code is refused while locked
        self.assertEqual(ctx.exception.code, "pickup_locked")
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, "ready")
        # Another store's touchscreen is not affected.
        self.assertWrongCode("NOPE99", store=make_store("Logan North", self.store.region))

    def test_lock_ends_after_a_minute(self):
        for _ in range(5):
            self.assertWrongCode("NOPE99")
        cache.delete(f"orders:pickup-locked:{self.store.id}")  # what the cache timeout does after a minute
        self.assertEqual(self.verify()["orderId"], self.order.id)


class ExpireCoolerOrdersTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.store = self.world.store
        self.now = timezone.now()

    def waiting(self, minutes, number=1, store=None, user=None):
        """A ready order that has waited `minutes` in cooler `number`."""
        store = store or self.store
        cooler = make_cooler(store, number)
        order = make_in_progress_order(store, pickup_code=f"WAIT{number:02d}")
        if user is not None:
            Order.objects.filter(id=order.id).update(user=user)
        update_order(STORE_SYSTEM, order.id, status="ready", cooler_id=cooler.id)
        PickupCooler.objects.filter(id=cooler.id).update(occupied_since=self.now - timedelta(minutes=minutes))
        return order, cooler

    def expire(self):
        with mock.patch.object(services.notifications, "notify") as notify:
            result = services.expire_cooler_orders(self.store.id, now=self.now)
        return result, notify

    def test_nothing_happens_before_half_the_wait(self):
        self.waiting(59)
        result, notify = self.expire()
        self.assertEqual(result, {"remindedOrderIds": [], "thrownOutOrderIds": []})
        notify.assert_not_called()

    def test_reminds_the_customer_at_half_the_wait(self):
        alice = make_user(self.store, "alice")
        order, cooler = self.waiting(60, user=alice)
        result, notify = self.expire()
        self.assertEqual(result["remindedOrderIds"], [order.id])
        recipients, kind, message = notify.call_args.args
        self.assertEqual((recipients, kind), ([alice], "pickup_reminder"))
        self.assertIn("cooler 1", message)
        self.assertIn("60 minutes", message)
        cooler.refresh_from_db()
        self.assertEqual(cooler.status, "in_use")

    def test_guest_reminder_is_attached_to_the_order(self):
        order, _ = self.waiting(90)
        _, notify = self.expire()
        self.assertEqual((notify.call_args.args[0], notify.call_args.kwargs["order"]), ([], order))

    def test_reminds_only_once(self):
        self.waiting(90)
        with mock.patch.object(services.notifications, "recently_notified", return_value=True) as seen:
            result, notify = self.expire()
        self.assertEqual(result["remindedOrderIds"], [])
        notify.assert_not_called()
        self.assertEqual(seen.call_args.args[1], "pickup_reminder")

    def test_throws_out_after_the_whole_wait_and_tells_managers(self):
        manager = make_user(self.store, "boss", role=roles.MANAGER)
        StaffAssignment(user=manager, store=self.store).save()
        order, cooler = self.waiting(120, number=4)
        result, notify = self.expire()
        self.assertEqual(result["thrownOutOrderIds"], [order.id])
        order.refresh_from_db()
        cooler.refresh_from_db()
        self.assertEqual((order.status, order.cooler_id), ("thrown_out", cooler.id))
        self.assertEqual(cooler.status, "empty")
        recipients, kind, message = notify.call_args.args
        self.assertEqual((list(recipients), kind), ([manager], "other"))
        self.assertIn("cooler 4", message)

    def test_thrown_out_without_managers_sends_no_store_alert(self):
        self.waiting(120)
        _, notify = self.expire()
        # Only the customer's order update (common.events.order_updated); no manager alert, since one with no
        # recipient would be readable by the customer.
        self.assertEqual([c.args[1] for c in notify.call_args_list], ["order_update"])

    def test_only_this_stores_coolers(self):
        other = make_store("Logan North", self.store.region)
        self.waiting(150, store=other)
        result, _ = self.expire()
        self.assertEqual(result["thrownOutOrderIds"], [])

    def test_a_cooler_that_fails_is_skipped(self):
        first, _ = self.waiting(150, number=1)
        second, _ = self.waiting(150, number=2)
        real = services.update_order

        def flaky(caller, order_id, **kw):
            if order_id == first.id:
                raise Conflict("Picked up meanwhile.", code="status_change_not_allowed")
            return real(caller, order_id, **kw)

        with mock.patch.object(services, "update_order", side_effect=flaky):
            result, _ = self.expire()
        self.assertEqual(result["thrownOutOrderIds"], [second.id])
        first.refresh_from_db()
        self.assertEqual(first.status, "ready")  # tried again on the next run

    def test_task_runs_for_this_nodes_store(self):
        order, _ = self.waiting(150)
        self.now = timezone.now()
        with mock.patch.object(services.notifications, "notify"):
            result = tasks.expire_cooler_orders.delay().get()
        self.assertEqual(result["thrownOutOrderIds"], [str(order.id)])


class StoreJobsOnOtherNodesTests(TestCase):
    """The jobs run on every node; only a store node has coolers (orders/tasks.py `_this_store`)."""

    def setUp(self):
        cache.clear()

    def test_supply_hub_skips_quietly(self):
        hub = NotFound("This server is a supply hub, not a store.", code="not_a_store")
        with mock.patch.object(tasks, "this_node_store", side_effect=hub), self.assertNoLogs("codepop.orders"):
            self.assertIsNone(tasks.expire_cooler_orders.delay().get())

    @override_settings(NODE_ID="11111111-1111-4111-8111-111111111111")
    def test_missing_node_warns_once_instead_of_failing(self):
        with self.assertLogs("codepop.orders", "WARNING") as logs:
            self.assertIsNone(tasks.expire_cooler_orders.delay().get())
        self.assertIn("not in the database", logs.output[0])
        with self.assertNoLogs("codepop.orders"):
            self.assertIsNone(tasks.expire_cooler_orders.delay().get())  # the next minute stays quiet
