"""Pickup devices: the cooler's touchscreen or QR reader signs in as the store system to call VerifyPickupCode."""

import shutil
import tempfile
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from common.models import AuditLog
from common.testing import make_store, make_user, make_world
from orders import config, services
from orders.models import OrderItem, QRCode
from orders.services import STORE_SYSTEM, update_order
from orders.tests.factories import make_cooler, make_in_progress_order
from users import keys, roles
from users.models import Node, StaffAssignment


@override_settings(PAYMENT_PROVIDER="fake")
class PickupDeviceTests(TestCase):
    def setUp(self):
        cache.clear()
        key_dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, key_dir, ignore_errors=True)
        override = override_settings(NODE_PRIVATE_KEY_FILE=str(key_dir / "node.pem"))
        override.enable()
        self.addCleanup(override.disable)
        keys.forget_cached_key()
        self.addCleanup(keys.forget_cached_key)

        self.world = make_world()
        self.store = self.world.store
        self.manager = self.staff("boss", roles.MANAGER, self.store)
        self.cooler = make_cooler(self.store, 3)
        self.order = make_in_progress_order(self.store, pickup_code="PICK23")
        OrderItem(order=self.order, drink=self.world.drinks["dirty_coke"], quantity=1, unit_price="3.50").save()
        self.qr = QRCode(
            order=self.order,
            qr_code_data=services.signing.dumps({"order": str(self.order.id), "code": "PICK23"}, salt="codepop.pickup"),
            expiration_time=timezone.now() + timedelta(days=1),
        )
        self.qr.save()
        update_order(STORE_SYSTEM, self.order.id, status="ready", cooler_id=self.cooler.id)

    def staff(self, username, role, store):
        user = make_user(store, username, role=role)
        StaffAssignment(user=user, store=store).save()
        return user

    def client_for(self, user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    def issue(self, user=None, store=None):
        store = store or self.store
        return self.client_for(user or self.manager).post(f"/api/v1/stores/{store.id}/pickup-devices/")

    def token(self, **kw):
        return services.issue_pickup_device_token(self.manager, self.store.id, **kw)["deviceToken"]

    def pickup(self, code="PICK23", token=None, store=None):
        body = {"pickupCode": code, "deviceToken": token if token is not None else self.token()}
        return APIClient().post(f"/api/v1/stores/{(store or self.store).id}/pickup/", body, format="json")

    def assertDeviceRefused(self, res):  # noqa: N802
        self.assertEqual(res.status_code, 403, res.data)
        self.assertEqual(res.data["error"]["code"], "pickup_device_invalid")

    # Setting a device up

    def test_manager_sets_up_a_device(self):
        res = self.issue()
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["storeId"], self.store.id)
        self.assertEqual(res.data["storeName"], self.store.name)
        self.assertTrue(res.data["deviceToken"])
        self.assertTrue(AuditLog.objects.filter(action="issue_pickup_device", entity_id=self.store.id).exists())

    def test_admin_and_super_admin_can_set_up_a_device(self):
        self.assertEqual(self.issue(self.staff("admin", roles.ADMIN, self.store)).status_code, 201)
        self.assertEqual(self.issue(make_user(self.store, "root", role=roles.SUPER_ADMIN)).status_code, 201)

    def test_customers_and_repair_staff_cannot_set_up_a_device(self):
        for user in (make_user(self.store, "alice"), self.staff("fixer", roles.REPAIR_STAFF, self.store)):
            res = self.issue(user)
            self.assertEqual(res.status_code, 403, user.role)

    def test_another_stores_manager_gets_not_found(self):
        other = self.staff("elsewhere", roles.MANAGER, make_store("Logan North"))
        res = self.issue(other)
        self.assertEqual((res.status_code, res.data["error"]["code"]), (404, "store_not_found"))

    def test_signed_out_device_cannot_be_set_up(self):
        res = APIClient().post(f"/api/v1/stores/{self.store.id}/pickup-devices/")
        self.assertEqual(res.status_code, 401)

    # Using it at the cooler

    def test_typed_code_unlocks_the_cooler(self):
        res = self.pickup(" pick23 ")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual((res.data["coolerNumber"], res.data["orderId"]), (3, self.order.id))
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, "picked_up")

    def test_scanned_qr_code_unlocks_the_cooler(self):
        res = self.pickup(self.qr.qr_code_data)
        self.assertEqual(res.status_code, 200, res.data)
        self.qr.refresh_from_db()
        self.assertIsNotNone(self.qr.used_at)

    def test_forged_qr_code_is_a_wrong_code(self):
        forged = self.qr.qr_code_data[:-4] + "AAAA"
        res = self.pickup(forged)
        self.assertEqual((res.status_code, res.data["error"]["code"]), (404, "pickup_code_invalid"))

    def test_wrong_codes_still_lock_the_touchscreen(self):
        token = self.token()
        for _ in range(config.PICKUP_CODE_MAX_FAILURES):
            self.pickup("NOPE99", token)
        res = self.pickup("PICK23", token)
        self.assertEqual((res.status_code, res.data["error"]["code"]), (403, "pickup_locked"))

    def test_missing_or_garbled_token_is_refused(self):
        for token in ("", "not-a-token", "e30.c2ln"):
            body = {"pickupCode": "PICK23", "deviceToken": token}
            res = APIClient().post(f"/api/v1/stores/{self.store.id}/pickup/", body, format="json")
            self.assertIn(res.status_code, (400, 403), token)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, "ready")

    def test_signed_in_user_without_a_device_token_is_refused(self):
        res = self.client_for(self.manager).post(
            f"/api/v1/stores/{self.store.id}/pickup/", {"pickupCode": "PICK23"}, format="json"
        )
        self.assertEqual(res.status_code, 400)

    def test_token_for_another_store_is_refused(self):
        other = make_store("Logan North")
        other_manager = self.staff("north", roles.MANAGER, other)
        token = services.issue_pickup_device_token(other_manager, other.id)["deviceToken"]
        self.assertDeviceRefused(self.pickup(token=token))

    def test_edited_token_is_refused(self):
        other = make_store("Logan North")
        other_token = services.issue_pickup_device_token(self.staff("north", roles.MANAGER, other), other.id)
        _, _, signature = self.token().partition(".")
        other_body = other_token["deviceToken"].partition(".")[0]
        self.assertDeviceRefused(self.pickup(token=f"{other_body}.{signature}", store=other))

    def test_expired_token_is_refused(self):
        token = self.token(now=timezone.now() - config.PICKUP_DEVICE_VALID_FOR - timedelta(minutes=1))
        self.assertDeviceRefused(self.pickup(token=token))

    def test_token_stops_working_when_the_node_key_is_revoked(self):
        token = self.token()
        Node.objects.filter(id=settings.NODE_ID).update(key_revoked_at=timezone.now())
        self.assertDeviceRefused(self.pickup(token=token))

    def test_token_from_another_node_is_refused(self):
        token = self.token()
        other_node = make_store("Logan North").node
        with override_settings(NODE_ID=str(other_node.id)):
            self.assertDeviceRefused(self.pickup(token=token))
