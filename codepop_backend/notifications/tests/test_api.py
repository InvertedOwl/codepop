"""Notifications API routes."""

from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient

from common.testing import make_user, make_world
from notifications.models import PushDevice
from notifications.tests.factories import make_notification, make_order


class NotificationsApiTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.alice = make_user(self.world.store)
        self.client = APIClient()

    def test_sign_in_required(self):
        for method, url in (("get", "/api/v1/me/notifications/"), ("post", "/api/v1/me/notifications/read/")):
            with self.subTest(url=url):
                self.assertEqual(getattr(self.client, method)(url).status_code, 401)

    def test_list_and_mark_read(self):
        first = make_notification(self.alice, type="low_stock")
        make_notification(self.alice, type="other")
        self.client.force_authenticate(self.alice)
        res = self.client.get("/api/v1/me/notifications/", {"types": "low_stock,machine_warning", "unreadOnly": "true"})
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual([r["id"] for r in res.data["notifications"]], [first.id])
        self.assertEqual(res.data["unreadCount"], 2)
        self.assertEqual(self.client.get("/api/v1/me/notifications/", {"types": "gossip"}).status_code, 400)

        res = self.client.post("/api/v1/me/notifications/read/", {"notificationIds": [str(first.id)]}, format="json")
        self.assertEqual((res.status_code, res.data["unreadCount"]), (200, 1))
        res = self.client.post("/api/v1/me/notifications/read/", {"all": True}, format="json")
        self.assertEqual(res.data["unreadCount"], 0)
        self.assertEqual(self.client.post("/api/v1/me/notifications/read/", {}, format="json").status_code, 400)

    def test_push_devices(self):
        self.client.force_authenticate(self.alice)
        res = self.client.post("/api/v1/me/push-devices/", {"deviceToken": "tok", "platform": "web"}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertIn("notificationsOptIn", res.data)
        bad = self.client.post("/api/v1/me/push-devices/", {"deviceToken": "tok", "platform": "pc"}, format="json")
        self.assertEqual(bad.status_code, 400)
        res = self.client.delete("/api/v1/me/push-devices/", {"deviceToken": "tok"}, format="json")
        self.assertEqual((res.status_code, res.data["removed"]), (200, True))
        self.assertFalse(PushDevice.objects.exists())
        res = self.client.delete("/api/v1/me/push-devices/", {"deviceToken": "tok"}, format="json")
        self.assertEqual(res.status_code, 404)


class OrderNotificationsApiTests(TestCase):
    def setUp(self):
        cache.clear()
        self.world = make_world()
        self.order = make_order(None, self.world.store, self.world.drinks["dirty_coke"])
        self.url = "/api/v1/notifications/order/"
        self.body = {"orderId": str(self.order.id), "pickupCode": self.order.pickup_code}

    def test_guest_reads_its_order_notifications(self):
        res = APIClient().post(self.url, self.body, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual([r["message"] for r in res.data["notifications"]], ["Order placed"])

    def test_wrong_code_is_404(self):
        res = APIClient().post(self.url, {**self.body, "pickupCode": "NOPE99"}, format="json")
        self.assertEqual(res.status_code, 404)

    def test_polling_faster_than_every_15_seconds_is_rejected(self):
        client = APIClient()
        codes = [client.post(self.url, self.body, format="json").status_code for _ in range(5)]
        self.assertEqual(codes, [200, 200, 200, 200, 429])
