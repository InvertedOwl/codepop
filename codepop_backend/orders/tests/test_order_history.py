"""GetOrderHistory: the user's orders from each of their known stores (LLD User Management > Recommendation
service, and the module introduction's "known stores")."""

import json
from datetime import timedelta
from decimal import Decimal

from django.utils import timezone
from rest_framework.test import APIClient

from common.errors import NotFound, NotPermitted
from common.sync import QUERY_PATH
from common.testing import make_user
from common.tests.test_sync_engine import FakeTransport, SyncTestCase
from orders import services
from orders.models import Order
from users import roles
from users.models import StaffAssignment


def make_order(store, user, code, *, minutes_ago=0):
    order = Order(
        store=store,
        user=user,
        status="waiting_to_start",
        start_method="start_button",
        pickup_code=code,
        total_price=Decimal("5.00"),
        created_at=timezone.now() - timedelta(minutes=minutes_ago),
    )
    order.save()
    return order


def remote_order(store, code, *, minutes_ago):
    """An order as another store's node answers it (JSON values)."""
    created = (timezone.now() - timedelta(minutes=minutes_ago)).isoformat()
    return {
        "id": f"00000000-0000-4000-8000-{minutes_ago:012d}",
        "storeId": str(store.id),
        "storeName": store.name,
        "totalPrice": "4.00",
        "createdAt": created,
        "pickupCode": code,
        "qrCodeData": "qr",
        "coolerId": None,
        "coolerNumber": None,
    }


def staff(store, username, role):
    extra = {"region": store.region} if role == roles.LOGISTICS_MANAGER else {}
    user = make_user(store, username, role=role, **extra)
    if role in roles.STORE_SCOPED_ROLES:
        StaffAssignment(user=user, store=store).save()
    return user


class GetOrderHistoryTests(SyncTestCase):
    """This node is the world store (region C). Ogden is in the same region; Boise is in region G."""

    def setUp(self):
        super().setUp()
        self.alice = make_user(self.boise.store, "alice")  # known stores: this store and Boise
        self.boise_order = remote_order(self.boise.store, "BOI001", minutes_ago=5)
        FakeTransport.answers[QUERY_PATH] = lambda url, data: (
            {"items": [self.boise_order]} if url == "http://boise" else {"items": []}
        )

    def test_merges_known_stores_newest_first(self):
        older = make_order(self.world.store, self.alice, "OLD001", minutes_ago=30)
        newer = make_order(self.world.store, self.alice, "NEW001", minutes_ago=1)
        make_order(self.world.store, make_user(self.world.store, "bob"), "BOB001")  # someone else's
        result = services.get_order_history(self.alice, self.alice.id)
        self.assertEqual([o["id"] for o in result["orders"]], [str(newer.id), self.boise_order["id"], str(older.id)])
        self.assertEqual(result["unreachableStoreIds"], [])
        self.assertEqual(result["orders"][0]["pickupCode"], "NEW001")  # the user sees their codes
        self.assertEqual(result["orders"][0]["totalPrice"], "5.00")  # money stays a string

    def test_orders_held_here_at_other_stores_are_listed_too(self):
        at_ogden = make_order(self.ogden.store, self.alice, "OGD001", minutes_ago=10)  # backup copy here
        result = services.get_order_history(self.alice, self.alice.id)
        self.assertIn(str(at_ogden.id), [o["id"] for o in result["orders"]])
        self.assertEqual(len(result["orders"]), 2)  # plus Boise's, each order once

    def test_asks_the_stores_node_with_the_registered_query(self):
        services.get_order_history(self.alice, self.alice.id)
        query = next(data for base, path, data in FakeTransport.calls if path == QUERY_PATH)
        self.assertEqual(query["query"], services.order_history_at.fan_out_name)
        self.assertEqual((query["storeId"], query["userId"]), (str(self.boise.store.id), str(self.alice.id)))

    def test_an_unreachable_store_is_listed(self):
        FakeTransport.down = {"http://boise"}
        make_order(self.world.store, self.alice, "HER001")
        result = services.get_order_history(self.alice, self.alice.id)
        self.assertEqual([o["pickupCode"] for o in result["orders"]], ["HER001"])
        self.assertEqual(result["unreachableStoreIds"], [str(self.boise.store.id)])

    def test_admin_for_the_users_store(self):
        bob = make_user(self.world.store, "bob")  # home store: this one, so his only known store
        order = make_order(self.world.store, bob, "BOB001")
        admin = staff(self.world.store, "admin", roles.ADMIN)
        result = services.get_order_history(admin, bob.id)
        self.assertEqual([o["id"] for o in result["orders"]], [str(order.id)])
        self.assertEqual(result["orders"][0]["pickupCode"], "BOB001")  # staff for the order's store

    def test_codes_at_stores_outside_the_admins_scope_are_hidden(self):
        admin = staff(self.boise.store, "boise-admin", roles.ADMIN)  # covers Alice's home store (Boise)
        make_order(self.world.store, self.alice, "HER001")
        result = services.get_order_history(admin, self.alice.id)
        by_store = {o["storeId"]: o for o in result["orders"]}
        self.assertEqual(by_store[str(self.boise.store.id)]["pickupCode"], "BOI001")
        here = by_store[str(self.world.store.id)]
        for key in ("pickupCode", "qrCodeData", "coolerId", "coolerNumber"):
            self.assertNotIn(key, here)

    def test_super_admin_sees_every_code(self):
        make_order(self.world.store, self.alice, "HER001")
        boss = staff(self.world.store, "boss", roles.SUPER_ADMIN)
        result = services.get_order_history(boss, self.alice.id)
        self.assertEqual({o["pickupCode"] for o in result["orders"]}, {"HER001", "BOI001"})

    def test_errors(self):
        with self.assertRaises(NotPermitted) as ctx:
            services.get_order_history(None, self.alice.id)
        self.assertEqual(ctx.exception.code, "sign_in_required")
        for role in (roles.ACCOUNT_USER, roles.MANAGER, roles.REPAIR_STAFF, roles.LOGISTICS_MANAGER):
            other = staff(self.boise.store, f"other-{role}", role)
            with self.assertRaises(NotPermitted, msg=role):
                services.get_order_history(other, self.alice.id)
        other_admin = staff(self.world.store, "other-admin", roles.ADMIN)  # not Alice's home store
        with self.assertRaises(NotFound) as ctx:
            services.get_order_history(other_admin, self.alice.id)
        self.assertEqual(ctx.exception.code, "user_not_found")
        boss = staff(self.world.store, "boss", roles.SUPER_ADMIN)
        with self.assertRaises(NotFound):
            services.get_order_history(boss, "11111111-1111-4111-8111-111111111111")


class OrderHistoryApiTests(SyncTestCase):
    def setUp(self):
        super().setUp()
        FakeTransport.answers[QUERY_PATH] = {"items": []}
        self.alice = make_user(self.world.store, "alice")
        self.client = APIClient()
        self.client.force_authenticate(self.alice)

    def test_me_orders(self):
        make_order(self.world.store, self.alice, "HER001")
        data = self.client.get("/api/v1/me/orders/").json()
        self.assertEqual([o["pickupCode"] for o in data["orders"]], ["HER001"])
        self.assertEqual(data["unreachableStoreIds"], [])
        self.assertEqual(APIClient().get("/api/v1/me/orders/").status_code, 401)

    def test_another_users_orders(self):
        admin = staff(self.world.store, "admin", roles.ADMIN)
        admin_client = APIClient()
        admin_client.force_authenticate(admin)
        self.assertEqual(admin_client.get(f"/api/v1/users/{self.alice.id}/orders/").status_code, 200)
        stranger = APIClient()
        stranger.force_authenticate(make_user(self.world.store, "stranger"))
        self.assertEqual(stranger.get(f"/api/v1/users/{self.alice.id}/orders/").status_code, 403)

    def test_another_node_can_run_the_query_here(self):
        order = make_order(self.world.store, self.alice, "HER001")
        body = json.dumps(
            {
                "query": services.order_history_at.fan_out_name,
                "storeId": str(self.world.store.id),
                "userId": str(self.alice.id),
                "params": {"limit": 50},
            }
        ).encode()
        response = self.client.post(
            QUERY_PATH, data=body, content_type="application/json", **self.ogden.headers(QUERY_PATH, body)
        )
        self.assertEqual([o["id"] for o in response.json()["items"]], [str(order.id)])
