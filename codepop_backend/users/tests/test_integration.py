"""Sprint 2 Integration and Verification (LLD), checked end to end through the API:

- "Verify that a customer can order from different store locations using the same account."
- "Verify that store-level managers cannot access another store's restricted information."
  (LLD Testing, Role tests: "every role is tested against what it should and shouldn't be able to see".)

Every request signs in with a real token, so scope comes from the caller's account, never from request data.
These run on one database. Orders kept on another store's node (GetOrderHistory over "known stores") are
covered by the multi-node staging tests, not here.
"""

from django.conf import settings
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from catalog.models import Inventory
from common.testing import TEST_PASSWORD, make_store, make_user, make_world, stock
from orders.models import StoreExpense
from orders.tests.factories import make_cooler, make_paid_order, make_working_machine
from users import roles
from users.models import Region

LOGIN = "/api/v1/auth/login/"
DATES = {"startDate": "2026-11-01", "endDate": "2026-11-07"}


def assign(user, store):
    """Give a store-scoped staff member their staffAssignment (make_user only sets the home store)."""
    user.staff_assignments.create(store=store, origin_node_id=settings.NODE_ID, version=1)
    return user


def signed_in(user):
    """An APIClient carrying `user`'s login token."""
    client = APIClient()
    res = client.post(LOGIN, {"usernameOrEmail": user.username, "password": TEST_PASSWORD})
    assert res.status_code == 200, res.data
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {res.data['token']}")
    return client


class TwoStoreWorld(TestCase):
    """Store A ("Logan Main") and store B ("Logan North") in region C, store D in region D, all stocked,
    each with a cooler and one paid order, and a staff member of every role for store A."""

    def setUp(self):
        self.world = make_world()
        self.store_a = self.world.store
        self.store_b = make_store("Logan North", self.world.region, lat="41.760", lng="-111.830")
        region_d, _ = Region.objects.get_or_create(name="D")
        self.store_d = make_store("Evanston", region_d, lat="41.268", lng="-110.963")
        for store in (self.store_b, self.store_d):
            for ingredient in self.world.ingredients.values():
                stock(store, ingredient)
        for store in (self.store_a, self.store_b, self.store_d):
            make_cooler(store)

        self.drink = self.world.drinks["dirty_coke"]
        self.order_a = make_paid_order(self.store_a, self.drink, pickup_code="AAA111")
        self.order_b = make_paid_order(self.store_b, self.drink, pickup_code="BBB222")
        self.order_d = make_paid_order(self.store_d, self.drink, pickup_code="DDD333")

        self.carol = make_user(self.store_a, "carol")  # a customer whose home store is A
        self.bob = make_user(self.store_b, "bob")  # a customer whose home store is B
        self.manager_a = assign(make_user(self.store_a, "mgr_a", role=roles.MANAGER), self.store_a)
        self.admin_a = assign(make_user(self.store_a, "admin_a", role=roles.ADMIN), self.store_a)
        self.repair_a = assign(make_user(self.store_a, "repair_a", role=roles.REPAIR_STAFF), self.store_a)
        self.logistics_c = make_user(
            self.store_a, "logistics_c", role=roles.LOGISTICS_MANAGER, region=self.world.region
        )
        self.root = make_user(self.store_a, "root", role=roles.SUPER_ADMIN)

    def assertBlocked(self, res, *leaked_ids):
        """Refused (403 or 404), and none of `leaked_ids` appear anywhere in the response."""
        self.assertIn(res.status_code, (403, 404), res.content)
        self.assertNoLeak(res, *leaked_ids)

    def assertNoLeak(self, res, *ids):
        body = res.content.decode()
        for value in ids:
            self.assertNotIn(str(value), body, f"{value} leaked into {res.request['PATH_INFO']}")


@override_settings(STORE_TAX_RATE=0.10, PAYMENT_PROVIDER="fake")
class OneAccountManyStoresTests(TwoStoreWorld):
    """LLD: a customer can order from different store locations using the same account."""

    def place(self, client, store, quantity=1):
        body = {
            "storeId": str(store.id),
            "items": [{"drinkId": str(self.drink.id), "quantity": quantity}],
            "startMethod": "start_button",
        }
        res = client.post("/api/v1/orders/", body, format="json")
        self.assertEqual(res.status_code, 201, res.data)
        return res.data

    def quantities(self, store):
        return {inv.ingredient_id: inv.quantity for inv in Inventory.objects.filter(store=store)}

    def test_same_account_orders_at_two_stores_in_one_region(self):
        carol = signed_in(self.carol)
        at_a, at_b = self.place(carol, self.store_a), self.place(carol, self.store_b, quantity=2)

        self.assertEqual((str(at_a["storeId"]), str(at_b["storeId"])), (str(self.store_a.id), str(self.store_b.id)))
        self.assertEqual((str(at_a["userId"]), str(at_b["userId"])), (str(self.carol.id), str(self.carol.id)))
        # Priced on the server, the same way at both stores: $3.50 a drink plus 10% tax.
        self.assertEqual((str(at_a["totalPrice"]), str(at_b["totalPrice"])), ("3.85", "7.70"))

    def test_same_account_orders_at_a_store_in_another_region(self):
        carol = signed_in(self.carol)
        at_d = self.place(carol, self.store_d)
        self.assertEqual(str(at_d["storeId"]), str(self.store_d.id))

    def test_order_history_lists_orders_from_every_store(self):
        carol = signed_in(self.carol)
        ids = {str(self.place(carol, store)["id"]) for store in (self.store_a, self.store_b, self.store_d)}

        res = carol.get("/api/v1/me/orders/")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual({str(o["id"]) for o in res.data["orders"]}, ids)

    def test_each_order_is_visible_to_its_owner_with_its_pickup_code(self):
        carol = signed_in(self.carol)
        for store in (self.store_a, self.store_b):
            order = self.place(carol, store)
            res = carol.get(f"/api/v1/orders/{order['id']}/")
            self.assertEqual(res.status_code, 200, res.data)
            self.assertEqual(res.data["pickupCode"], order["pickupCode"])

    def test_paying_and_starting_at_store_b_uses_store_b_stock_only(self):
        make_working_machine(self.store_b)
        carol = signed_in(self.carol)
        before_a, before_b = self.quantities(self.store_a), self.quantities(self.store_b)
        order = self.place(carol, self.store_b)
        code = order["pickupCode"]

        start = carol.post(f"/api/v1/orders/{order['id']}/payments/", {"pickupCode": code}, format="json")
        self.assertEqual(start.status_code, 201, start.data)
        paid = carol.post(
            f"/api/v1/dev/fake-payments/{start.data['payment']['processorPaymentId']}/", {"outcome": "succeed"}
        )
        self.assertTrue(paid.data["isPaidInFull"], paid.data)
        started = carol.patch(f"/api/v1/orders/{order['id']}/", {"status": "in_progress", "pickupCode": code})
        self.assertEqual(started.data["status"], "in_progress", started.data)

        self.assertEqual(self.quantities(self.store_a), before_a)
        coke = self.world.ingredients["coke"].id
        self.assertLess(self.quantities(self.store_b)[coke], before_b[coke])

    def test_another_customer_cannot_see_carols_order_at_either_store(self):
        carol, bob = signed_in(self.carol), signed_in(self.bob)
        for store in (self.store_a, self.store_b):
            order = self.place(carol, store)
            self.assertBlocked(bob.get(f"/api/v1/orders/{order['id']}/"), order["pickupCode"])
        self.assertEqual(bob.get("/api/v1/me/orders/").data["orders"], [])


class ManagerStoreBoundaryTests(TwoStoreWorld):
    """LLD: store-level managers cannot access another store's restricted information."""

    def setUp(self):
        super().setUp()
        self.client = signed_in(self.manager_a)

    def store_urls(self, store):
        """(label, method, url, query or body) for every manager request that names a store."""
        return [
            ("store orders", "get", f"/api/v1/stores/{store.id}/orders/", {}),
            ("store expenses", "get", f"/api/v1/stores/{store.id}/expenses/", DATES),
            (
                "add expense",
                "post",
                f"/api/v1/stores/{store.id}/expenses/",
                {"category": "supplies", "amount": "5.00", "description": "cups", "date": "2026-11-02"},
            ),
            ("revenue", "get", "/api/v1/revenue/", {**DATES, "storeId": str(store.id)}),
            ("order stats", "get", "/api/v1/order-stats/", {**DATES, "storeId": str(store.id)}),
        ]

    def call(self, client, method, url, data):
        if method == "get":
            return client.get(url, data)
        return client.post(url, data, format="json")

    def test_manager_can_use_every_endpoint_for_their_own_store(self):
        for label, method, url, data in self.store_urls(self.store_a):
            with self.subTest(label):
                res = self.call(self.client, method, url, data)
                self.assertIn(res.status_code, (200, 201), res.content)

    def test_manager_is_refused_every_endpoint_for_another_store(self):
        for label, method, url, data in self.store_urls(self.store_b):
            with self.subTest(label):
                self.assertBlocked(self.call(self.client, method, url, data), self.order_b.id, self.order_b.pickup_code)
        self.assertFalse(StoreExpense.objects.filter(store=self.store_b).exists())

    def test_manager_cannot_open_another_stores_order(self):
        self.assertBlocked(self.client.get(f"/api/v1/orders/{self.order_b.id}/"), self.order_b.pickup_code)
        mine = self.client.get(f"/api/v1/orders/{self.order_a.id}/")
        self.assertEqual(mine.status_code, 200, mine.content)

    def test_manager_cannot_change_another_stores_order(self):
        res = self.client.patch(f"/api/v1/orders/{self.order_b.id}/", {"status": "in_progress"})
        self.assertBlocked(res, self.order_b.pickup_code)
        self.order_b.refresh_from_db()
        self.assertEqual(self.order_b.status, "waiting_to_start")

    def test_reports_without_a_store_cover_only_the_managers_store(self):
        for url in ("/api/v1/revenue/", "/api/v1/order-stats/"):
            with self.subTest(url):
                res = self.client.get(url, DATES)
                self.assertEqual(res.status_code, 200, res.content)
                self.assertNoLeak(res, self.store_b.id, self.store_b.name, self.store_d.id)

    def test_another_stores_inventory_shows_only_what_customers_see(self):
        res = self.client.get(f"/api/v1/stores/{self.store_b.id}/inventory/")
        self.assertEqual(res.status_code, 200, res.content)
        for item in res.data["ingredients"]:
            self.assertNotIn("quantity", item)
            self.assertNotIn("lowStockThreshold", item)
        mine = self.client.get(f"/api/v1/stores/{self.store_a.id}/inventory/")
        self.assertIn("quantity", mine.data["ingredients"][0])

    def test_manager_cannot_change_another_stores_inventory(self):
        coke = self.world.ingredients["coke"]
        before = Inventory.objects.get(store=self.store_b, ingredient=coke).quantity
        res = self.client.post(
            f"/api/v1/stores/{self.store_b.id}/inventory/",
            {"ingredientId": str(coke.id), "changeAmount": "-10", "reason": "waste"},
            format="json",
        )
        self.assertIn(res.status_code, (403, 404), res.content)
        self.assertEqual(Inventory.objects.get(store=self.store_b, ingredient=coke).quantity, before)

    def test_manager_cannot_look_up_accounts(self):
        self.assertBlocked(self.client.get(f"/api/v1/users/{self.bob.id}/"), self.bob.email)
        self.assertBlocked(self.client.get("/api/v1/users/", {"storeId": str(self.store_b.id)}), self.bob.email)

    def test_manager_cannot_edit_another_store(self):
        res = self.client.patch(f"/api/v1/stores/{self.store_b.id}/", {"name": "Taken Over"}, format="json")
        self.assertIn(res.status_code, (403, 404), res.content)
        self.store_b.refresh_from_db()
        self.assertEqual(self.store_b.name, "Logan North")


class OtherRoleBoundaryTests(TwoStoreWorld):
    """LLD Testing, Role tests: the same boundary for admins, repair staff, logistics managers and customers,
    with a super admin as the control who may see every store."""

    def test_admin_sees_only_their_own_stores_accounts(self):
        admin = signed_in(self.admin_a)
        self.assertEqual(admin.get(f"/api/v1/users/{self.carol.id}/").status_code, 200)
        self.assertBlocked(admin.get(f"/api/v1/users/{self.bob.id}/"), self.bob.email)
        self.assertBlocked(admin.get("/api/v1/users/", {"storeId": str(self.store_b.id)}), self.bob.email)

        everyone = admin.get("/api/v1/users/")
        self.assertEqual(everyone.status_code, 200, everyone.content)
        self.assertNoLeak(everyone, self.bob.id, self.bob.email)

    def test_admin_cannot_edit_or_freeze_another_stores_account(self):
        admin = signed_in(self.admin_a)
        self.assertIn(
            admin.patch(f"/api/v1/users/{self.bob.id}/", {"name": "X"}, format="json").status_code, (403, 404)
        )
        self.assertIn(
            admin.put(f"/api/v1/users/{self.bob.id}/frozen/", {"frozen": True}, format="json").status_code, (403, 404)
        )
        self.bob.refresh_from_db()
        self.assertEqual((self.bob.name, self.bob.is_frozen), ("Bob", False))

    def test_admin_is_refused_another_stores_orders_and_revenue(self):
        admin = signed_in(self.admin_a)
        self.assertBlocked(admin.get(f"/api/v1/stores/{self.store_b.id}/orders/"), self.order_b.pickup_code)
        self.assertBlocked(admin.get("/api/v1/revenue/", {**DATES, "storeId": str(self.store_b.id)}))
        self.assertBlocked(admin.get(f"/api/v1/orders/{self.order_b.id}/"), self.order_b.pickup_code)

    def test_repair_staff_see_no_orders_revenue_or_accounts(self):
        repair = signed_in(self.repair_a)
        for store in (self.store_a, self.store_b):
            with self.subTest(store=store.name):
                self.assertBlocked(repair.get(f"/api/v1/stores/{store.id}/orders/"))
                self.assertBlocked(repair.get("/api/v1/revenue/", {**DATES, "storeId": str(store.id)}))
        self.assertBlocked(repair.get(f"/api/v1/orders/{self.order_a.id}/"), self.order_a.pickup_code)
        self.assertBlocked(repair.get(f"/api/v1/users/{self.carol.id}/"), self.carol.email)

    def test_logistics_manager_sees_stock_only_in_their_region(self):
        logistics = signed_in(self.logistics_c)
        for store in (self.store_a, self.store_b):
            with self.subTest(store=store.name):
                res = logistics.get(f"/api/v1/stores/{store.id}/inventory/")
                self.assertIn("quantity", res.data["ingredients"][0], res.content)
        other_region = logistics.get(f"/api/v1/stores/{self.store_d.id}/inventory/")
        self.assertEqual(other_region.status_code, 200, other_region.content)
        self.assertNotIn("quantity", other_region.data["ingredients"][0])

    def test_logistics_manager_sees_no_orders_or_accounts(self):
        logistics = signed_in(self.logistics_c)
        self.assertBlocked(logistics.get(f"/api/v1/stores/{self.store_a.id}/orders/"))
        self.assertBlocked(logistics.get(f"/api/v1/orders/{self.order_a.id}/"), self.order_a.pickup_code)
        self.assertBlocked(logistics.get(f"/api/v1/users/{self.carol.id}/"), self.carol.email)

    def test_customer_sees_no_staff_data_at_their_own_store(self):
        carol = signed_in(self.carol)
        self.assertBlocked(carol.get(f"/api/v1/stores/{self.store_a.id}/orders/"), self.order_a.pickup_code)
        self.assertBlocked(carol.get("/api/v1/revenue/", DATES))
        self.assertBlocked(carol.get(f"/api/v1/users/{self.bob.id}/"), self.bob.email)
        inventory = carol.get(f"/api/v1/stores/{self.store_a.id}/inventory/")
        self.assertNotIn("quantity", inventory.data["ingredients"][0])

    def test_super_admin_sees_every_store(self):
        root = signed_in(self.root)
        for store, order in ((self.store_a, self.order_a), (self.store_b, self.order_b), (self.store_d, self.order_d)):
            with self.subTest(store=store.name):
                self.assertEqual(root.get(f"/api/v1/stores/{store.id}/orders/").status_code, 200)
                self.assertEqual(root.get(f"/api/v1/orders/{order.id}/").status_code, 200)
                self.assertEqual(root.get("/api/v1/revenue/", {**DATES, "storeId": str(store.id)}).status_code, 200)
        self.assertEqual(root.get(f"/api/v1/users/{self.bob.id}/").status_code, 200)
