"""GetPopularIngredients: the staff report, its permissions and errors, and the internal ranking."""

from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from ai_recommendation import services
from ai_recommendation.tests.factories import make_counted_order, make_staff
from catalog.models import Inventory
from catalog.services import record_inventory_change, store_today
from common.errors import InvalidInput, NotFound, NotPermitted
from common.testing import make_store, make_user, make_world, stock
from orders import services as orders_services
from users import roles

URL = "/api/v1/ai/popular-ingredients/"


class PopularIngredientsTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.store = self.world.store
        self.i = self.world.ingredients
        self.d = self.world.drinks
        self.manager = make_staff(self.store)
        self.alice = make_user(self.store)
        self.today = store_today(self.store)
        self.start = self.today - timedelta(days=6)  # a 7-day report
        now = timezone.now()
        self.coke_orders = [make_counted_order(self.alice, self.store, self.d["dirty_coke"]) for _ in range(2)]
        make_counted_order(self.alice, self.store, self.d["cherry_sprite"])
        # Not counted: never started, and outside the dates.
        orders_services.create_order(
            self.alice, store_id=self.store.id, items=[(self.d["cherry_sprite"].id, 1)], start_method="start_button"
        )
        make_counted_order(self.alice, self.store, self.d["dirty_coke"], started_at=now - timedelta(days=30))
        # The 7 days before the report: one Cherry Sprite.
        make_counted_order(self.alice, self.store, self.d["cherry_sprite"], started_at=now - timedelta(days=10))

    def report(self, caller=None, **kwargs):
        kwargs.setdefault("store_id", self.store.id)
        kwargs.setdefault("start_date", self.start)
        kwargs.setdefault("end_date", self.today)
        return services.get_popular_ingredients(caller or self.manager, **kwargs)

    def test_ranks_by_order_count_with_share_and_change(self):
        rows = {row["name"]: row for row in self.report()}
        self.assertEqual([r["name"] for r in self.report()][:3], ["Coke", "Cream", "Vanilla"])
        vanilla, cherry = rows["Vanilla"], rows["Cherry"]
        self.assertEqual((vanilla["orderCount"], vanilla["rank"]), (2, 3))
        self.assertEqual(vanilla["shareOfOrders"], round(2 / 3, 4))
        self.assertEqual((vanilla["previousOrderCount"], vanilla["orderCountChange"]), (0, 2))
        self.assertEqual((cherry["orderCount"], cherry["previousOrderCount"], cherry["orderCountChange"]), (1, 1, 0))
        self.assertEqual(vanilla["unit"], "pump")

    def test_total_used_comes_from_order_usage_only(self):
        inv = Inventory.objects.get(store=self.store, ingredient=self.i["vanilla"])
        for order in self.coke_orders:
            record_inventory_change(inv, Decimal("-2"), "order", order=order)
        record_inventory_change(inv, Decimal("-5"), "waste")
        rows = {row["name"]: row for row in self.report()}
        self.assertEqual(rows["Vanilla"]["totalUsed"], Decimal("4.00"))
        self.assertEqual(rows["Cherry"]["totalUsed"], Decimal("0.00"))

    def test_category_and_limit(self):
        rows = self.report(category="syrup", limit=1)
        self.assertEqual([(r["name"], r["rank"]) for r in rows], [("Vanilla", 1)])

    def test_internal_callers_get_only_ids_and_ranks(self):
        # The default window is the last 30 days, so the Cherry Sprite from 10 days ago counts too:
        # Cherry and Vanilla both have 2 orders, and ties go by name.
        rows = services.get_popular_ingredients(None, self.store.id, category="syrup", internal=True)
        self.assertEqual(
            rows, [{"ingredientId": self.i["cherry"].id, "rank": 1}, {"ingredientId": self.i["vanilla"].id, "rank": 2}]
        )

    def test_without_a_store_it_covers_the_callers_stores(self):
        other = make_store("Logan North")
        for ing in self.i.values():
            stock(other, ing)
        make_counted_order(self.alice, other, self.d["cherry_sprite"])
        boss = make_user(self.store, "boss", role=roles.SUPER_ADMIN)
        cherry = {r["name"]: r for r in self.report(boss, store_id=None)}["Cherry"]
        self.assertEqual(cherry["orderCount"], 2)  # both stores
        cherry = {r["name"]: r for r in self.report(store_id=None)}["Cherry"]
        self.assertEqual(cherry["orderCount"], 1)  # only the manager's store

    def test_logistics_manager_for_the_region_can_see_it(self):
        lou = make_staff(self.store, "lou", role=roles.LOGISTICS_MANAGER, region=self.store.region)
        self.assertTrue(self.report(lou))

    def test_errors(self):
        cases = [
            ({"category": "juice"}, "category_invalid"),
            ({"start_date": self.today, "end_date": self.start}, "date_range_invalid"),
            ({"start_date": self.today - timedelta(days=400)}, "date_range_invalid"),
            ({"limit": 0}, "limit_invalid"),
            ({"limit": 101}, "limit_invalid"),
        ]
        for kwargs, code in cases:
            with self.subTest(code=code, kwargs=kwargs):
                with self.assertRaises(InvalidInput) as raised:
                    self.report(**kwargs)
                self.assertEqual(raised.exception.code, code)
        with self.assertRaises(NotFound):
            self.report(store_id="00000000-0000-0000-0000-000000000000")

    def test_customers_and_other_stores_staff_are_not_permitted(self):
        with self.assertRaises(NotPermitted):
            self.report(self.alice)
        with self.assertRaises(NotPermitted):
            services.get_popular_ingredients(None, self.store.id, self.start, self.today)
        other = make_store("Logan North")
        with self.assertRaises(NotPermitted):
            self.report(make_staff(other, "olive"))

    def test_api(self):
        client = APIClient()
        params = {"storeId": str(self.store.id), "startDate": str(self.start), "endDate": str(self.today)}
        self.assertEqual(client.get(URL, params).status_code, 401)
        client.force_authenticate(self.manager)
        res = client.get(URL, {**params, "category": "syrup"})
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["ingredients"][0]["name"], "Vanilla")
        self.assertEqual(client.get(URL, {**params, "category": "juice"}).status_code, 400)
        client.force_authenticate(self.alice)
        self.assertEqual(client.get(URL, params).status_code, 403)
