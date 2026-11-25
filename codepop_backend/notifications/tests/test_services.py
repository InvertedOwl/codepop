"""The notify contract, push delivery, order_updated, and the five LLD notification functions."""

from datetime import timedelta
from unittest import mock

from django.test import TestCase
from django.utils import timezone

from catalog.models import Inventory
from common import events
from common.errors import InvalidInput, NotFound, NotPermitted
from common.models import SyncOutbox, SyncTombstone
from common.providers.push import FakePushProvider, PushResult
from common.testing import make_store, make_user, make_world
from notifications import services as n
from notifications.models import Notification, NotificationIngredient, PushDevice
from notifications.tests.factories import make_device, make_notification, make_order, make_staff


class NotifyTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.store = self.world.store
        self.manager = make_staff(self.store)
        self.admin = make_staff(self.store, "ada", role="admin")

    def test_one_notification_per_recipient_with_its_ingredients(self):
        coke, lime = self.world.ingredients["coke"], self.world.ingredients["lime"]
        created = n.notify(
            [self.manager, self.admin], n.LOW_STOCK, "Running low", store=self.store, ingredients=[coke, lime]
        )
        self.assertEqual([c.user for c in created], [self.manager, self.admin])
        self.assertEqual(NotificationIngredient.objects.count(), 4)
        self.assertTrue(SyncOutbox.objects.filter(entity_type="notification", entity_id=created[0].id).exists())

    def test_store_defaults_to_the_related_rows_store(self):
        inventory = Inventory.objects.get(store=self.store, ingredient=self.world.ingredients["coke"])
        (created,) = n.notify([self.manager], n.LOW_STOCK, "Coke is low", inventory=inventory)
        self.assertEqual(created.store, self.store)

    def test_a_guest_order_notification_has_no_user(self):
        order = make_order(None, self.store, self.world.drinks["dirty_coke"])
        (created,) = n.notify([], n.ORDER_UPDATE, "Ready", order=order)
        self.assertIsNone(created.user)
        self.assertEqual(created.store, self.store)

    def test_contract_argument_checks(self):
        cases = [
            ([self.manager], "gossip", "x", {}),
            ([self.manager], n.OTHER, "", {}),
            ([], n.OTHER, "x", {}),
            ([self.manager], n.LOW_STOCK, "x", {"alert_kind": n.SERVICE_UPCOMING}),
            ([self.manager], n.MACHINE_WARNING, "x", {"alert_kind": "soon"}),
        ]
        for recipients, type_, message, kwargs in cases:
            with self.subTest(type=type_, kwargs=kwargs), self.assertRaises(ValueError):
                n.notify(recipients, type_, message, **kwargs)

    def test_push_is_queued_after_commit_for_users_only(self):
        with mock.patch.object(n, "_queue_push") as queue:
            with self.captureOnCommitCallbacks(execute=True):
                created = n.notify([self.manager], n.OTHER, "Hi", store=self.store)
        queue.assert_called_once_with([created[0].id])

        order = make_order(None, self.store, self.world.drinks["dirty_coke"])
        with mock.patch.object(n, "_queue_push") as queue:
            with self.captureOnCommitCallbacks(execute=True):
                n.notify([], n.ORDER_UPDATE, "Ready", order=order)
        queue.assert_not_called()


class RepeatCheckTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.store = self.world.store
        self.manager = make_staff(self.store)
        self.since = timezone.now() - timedelta(hours=1)

    def test_recently_notified_matches_type_time_and_the_fields_given(self):
        from maintenance.tests.factories import make_machine

        machine = make_machine(self.store)
        n.notify([self.manager], n.MACHINE_WARNING, "Service due", machine=machine, alert_kind=n.SERVICE_UPCOMING)
        check = n.recently_notified
        self.assertTrue(check(self.manager, n.MACHINE_WARNING, since=self.since, machine=machine))
        self.assertTrue(
            check(self.manager, n.MACHINE_WARNING, since=self.since, machine=machine, alert_kind=n.SERVICE_UPCOMING)
        )
        self.assertFalse(
            check(self.manager, n.MACHINE_WARNING, since=self.since, machine=machine, alert_kind=n.SERVICE_OVERDUE)
        )
        self.assertFalse(check(self.manager, n.LOW_STOCK, since=self.since))
        self.assertFalse(check(self.manager, n.MACHINE_WARNING, since=timezone.now() + timedelta(seconds=1)))

    def test_unread_only_skips_read_notifications(self):
        (created,) = n.notify([self.manager], n.OTHER, "Hi", store=self.store)
        created.is_read = True
        created.save()
        self.assertTrue(n.recently_notified(self.manager, n.OTHER, since=self.since))
        self.assertFalse(n.recently_notified(self.manager, n.OTHER, since=self.since, unread_only=True))

    def test_already_reported_ingredients(self):
        i = self.world.ingredients
        n.notify([self.manager], n.LOW_STOCK, "Low", store=self.store, ingredients=[i["coke"]])
        lime_stock = Inventory.objects.get(store=self.store, ingredient=i["lime"])
        n.notify([self.manager], n.LOW_STOCK, "Lime low", inventory=lime_stock)  # single ingredient by inventory
        wanted = [i["coke"].id, i["lime"].id, i["vanilla"].id]
        self.assertEqual(
            n.already_reported_ingredients(self.store, wanted, since=self.since), {i["coke"].id, i["lime"].id}
        )
        later = timezone.now() + timedelta(seconds=1)
        self.assertEqual(n.already_reported_ingredients(self.store, wanted, since=later), set())
        other = make_store("Logan North")
        self.assertEqual(n.already_reported_ingredients(other, wanted, since=self.since), set())


class PushDeliveryTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.alice = make_user(self.world.store, notifications_opt_in=True)
        FakePushProvider.outbox.clear()

    def test_sends_to_each_device_of_an_opted_in_user(self):
        make_device(self.alice, "phone")
        make_device(self.alice, "tablet", "ios")
        notification = make_notification(self.alice, type="order_update", message="Your order is ready")
        self.assertEqual(n.send_push([notification.id]), 2)
        self.assertEqual({p["token"] for p in FakePushProvider.outbox}, {"phone", "tablet"})
        self.assertEqual(FakePushProvider.outbox[0]["title"], "Order update")
        self.assertEqual(FakePushProvider.outbox[0]["data"]["notificationId"], str(notification.id))

    def test_nothing_is_sent_without_opt_in(self):
        bob = make_user(self.world.store, "bob", notifications_opt_in=False)
        make_device(bob, "phone")
        self.assertEqual(n.send_push([make_notification(bob).id]), 0)
        self.assertEqual(FakePushProvider.outbox, [])

    def test_invalid_tokens_are_removed(self):
        make_device(self.alice, "good")
        bad = make_device(self.alice, "bad")
        with mock.patch.object(FakePushProvider, "send", return_value=PushResult(sent=1, invalid_tokens=["bad"])):
            n.send_push([make_notification(self.alice).id])
        self.assertEqual(list(PushDevice.objects.values_list("device_token", flat=True)), ["good"])
        self.assertTrue(SyncTombstone.objects.filter(entity_id=bad.id).exists())

    def test_a_provider_error_never_raises(self):
        make_device(self.alice, "phone")
        with mock.patch.object(FakePushProvider, "send", side_effect=RuntimeError("FCM down")):
            self.assertEqual(n.send_push([make_notification(self.alice).id]), 0)
        self.assertEqual(Notification.objects.count(), 1)

    def test_end_to_end_through_the_worker(self):
        make_device(self.alice, "phone")
        with self.captureOnCommitCallbacks(execute=True):
            n.notify([self.alice], n.OTHER, "Hello there", store=self.world.store)
        self.assertEqual([p["body"] for p in FakePushProvider.outbox], ["Hello there"])


class OrderUpdatedTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.alice = make_user(self.world.store)

    def test_an_account_users_order_notifies_the_user(self):
        order = make_order(self.alice, self.world.store, self.world.drinks["dirty_coke"])
        events.order_updated(order, "Status changed to ready")
        latest = Notification.objects.filter(order=order).latest("created_at", "version")
        self.assertEqual(
            (latest.user, latest.type, latest.message), (self.alice, "order_update", "Status changed to ready")
        )

    def test_a_guest_order_gets_a_notification_with_no_user(self):
        order = make_order(None, self.world.store, self.world.drinks["dirty_coke"])
        self.assertTrue(Notification.objects.filter(order=order, user__isnull=True, type="order_update").exists())


class GetNotificationsTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.store = self.world.store
        self.manager = make_staff(self.store)
        self.other_store = make_store("Logan North")
        now = timezone.now()
        self.rows = [
            make_notification(self.manager, type="low_stock", store=self.store, created_at=now - timedelta(hours=3)),
            make_notification(
                self.manager, type="machine_warning", store=self.store, created_at=now - timedelta(hours=2)
            ),
            make_notification(self.manager, type="other", store=self.other_store, created_at=now - timedelta(hours=1)),
        ]
        self.rows[0].is_read = True
        self.rows[0].save()
        make_notification(make_user(self.store, "bob"))  # someone else's

    def ids(self, result):
        return [row["id"] for row in result["notifications"]]

    def test_own_notifications_newest_first_with_unread_count(self):
        result = n.get_notifications(self.manager)
        self.assertEqual(self.ids(result), [r.id for r in reversed(self.rows)])
        self.assertEqual(result["unreadCount"], 2)
        self.assertEqual(result["unreachableStoreIds"], [])
        self.assertEqual(
            set(result["notifications"][0]),
            {
                "id",
                "type",
                "message",
                "storeId",
                "orderId",
                "inventoryId",
                "machineId",
                "qrCodeId",
                "isRead",
                "createdAt",
            },
        )

    def test_filters(self):
        self.assertEqual(
            self.ids(n.get_notifications(self.manager, unread_only=True)), [self.rows[2].id, self.rows[1].id]
        )
        self.assertEqual(self.ids(n.get_notifications(self.manager, types=["low_stock"])), [self.rows[0].id])
        self.assertEqual(self.ids(n.get_notifications(self.manager, store_id=self.other_store.id)), [self.rows[2].id])
        older = n.get_notifications(self.manager, before=self.rows[1].created_at)
        self.assertEqual(self.ids(older), [self.rows[0].id])
        self.assertEqual(self.ids(n.get_notifications(self.manager, limit=1)), [self.rows[2].id])

    def test_errors(self):
        with self.assertRaises(NotPermitted):
            n.get_notifications(None)
        with self.assertRaises(InvalidInput) as raised:
            n.get_notifications(self.manager, types=["gossip"])
        self.assertEqual(raised.exception.code, "type_invalid")
        for limit in (0, 201):
            with self.subTest(limit=limit), self.assertRaises(InvalidInput):
                n.get_notifications(self.manager, limit=limit)


class MarkReadTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.alice = make_user(self.world.store)
        self.rows = [make_notification(self.alice) for _ in range(3)]

    def test_marks_the_given_notifications(self):
        result = n.mark_notification_read(self.alice, notification_ids=[self.rows[0].id])
        self.assertEqual((result["markedCount"], result["unreadCount"]), (1, 2))
        self.rows[0].refresh_from_db()
        self.assertTrue(self.rows[0].is_read)
        self.assertTrue(SyncOutbox.objects.filter(entity_id=self.rows[0].id, operation="update").exists())

    def test_marks_all(self):
        result = n.mark_notification_read(self.alice, mark_all=True)
        self.assertEqual((result["markedCount"], result["unreadCount"]), (3, 0))

    def test_errors(self):
        with self.assertRaises(NotPermitted):
            n.mark_notification_read(None, mark_all=True)
        with self.assertRaises(InvalidInput):
            n.mark_notification_read(self.alice)
        bobs = make_notification(make_user(self.world.store, "bob"))
        with self.assertRaises(NotFound):
            n.mark_notification_read(self.alice, notification_ids=[self.rows[0].id, bobs.id])
        self.rows[0].refresh_from_db()
        self.assertFalse(self.rows[0].is_read)  # nothing changes when one is not found


class OrderNotificationsTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.order = make_order(None, self.world.store, self.world.drinks["dirty_coke"])
        self.manager = make_staff(self.world.store)
        n.notify([self.manager], n.OTHER, "Staff only", order=self.order)
        n.notify([], n.ORDER_UPDATE, "Ready for pickup", order=self.order)

    def test_returns_only_the_guest_notifications_and_marks_them_read(self):
        rows = n.get_order_notifications(self.order.id, self.order.pickup_code.lower())
        self.assertEqual([r["message"] for r in rows], ["Ready for pickup", "Order placed"])
        self.assertEqual({r["isRead"] for r in rows}, {False})  # as they were before this call
        again = n.get_order_notifications(self.order.id, self.order.pickup_code)
        self.assertEqual({r["isRead"] for r in again}, {True})

    def test_mark_read_false_leaves_them_unread(self):
        n.get_order_notifications(self.order.id, self.order.pickup_code, mark_read=False)
        self.assertFalse(Notification.objects.filter(order=self.order, user__isnull=True, is_read=True).exists())

    def test_a_wrong_code_is_not_found(self):
        for code in ("WRONG1", "", None):
            with self.subTest(code=code), self.assertRaises(NotFound):
                n.get_order_notifications(self.order.id, code)
        with self.assertRaises(NotFound):
            n.get_order_notifications("00000000-0000-0000-0000-000000000000", self.order.pickup_code)


class PushDeviceTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.alice = make_user(self.world.store)
        self.bob = make_user(self.world.store, "bob")

    def test_register_creates_then_refreshes(self):
        first = n.register_push_device(self.alice, device_token="tok", platform="android")
        self.assertEqual(first["device"]["platform"], "android")
        self.assertFalse(first["notificationsOptIn"])
        second = n.register_push_device(self.alice, device_token="tok", platform="android")
        self.assertEqual(second["device"]["id"], first["device"]["id"])
        self.assertGreaterEqual(second["device"]["lastSeenAt"], first["device"]["lastSeenAt"])

    def test_a_device_moves_to_whoever_signs_in_on_it(self):
        old = n.register_push_device(self.alice, device_token="shared", platform="ios")
        n.register_push_device(self.bob, device_token="shared", platform="ios")
        device = PushDevice.objects.get()
        self.assertEqual(device.user, self.bob)
        self.assertTrue(SyncTombstone.objects.filter(entity_id=old["device"]["id"]).exists())

    def test_register_errors(self):
        with self.assertRaises(NotPermitted):
            n.register_push_device(None, device_token="tok", platform="ios")
        for token, platform, code in (
            ("tok", "windows", "platform_invalid"),
            ("  ", "ios", "device_token_invalid"),
            ("x" * 4097, "ios", "device_token_invalid"),
        ):
            with self.subTest(code=code), self.assertRaises(InvalidInput) as raised:
                n.register_push_device(self.alice, device_token=token, platform=platform)
            self.assertEqual(raised.exception.code, code)

    def test_remove(self):
        make_device(self.alice, "tok")
        with self.assertRaises(NotFound):
            n.remove_push_device(self.bob, device_token="tok")  # someone else's device
        self.assertTrue(n.remove_push_device(self.alice, device_token="tok"))
        self.assertFalse(PushDevice.objects.exists())
        with self.assertRaises(NotFound):
            n.remove_push_device(self.alice, device_token="tok")
        with self.assertRaises(NotPermitted):
            n.remove_push_device(None, device_token="tok")
