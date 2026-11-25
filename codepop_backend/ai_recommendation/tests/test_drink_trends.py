"""GetDrinkTrends: the staff report, the public Home-page list, internal ranks, and errors."""

from datetime import timedelta
from decimal import Decimal

from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from ai_recommendation import services
from ai_recommendation.tests.factories import make_counted_order, make_staff
from catalog.services import store_today
from common.errors import InvalidInput, NotFound
from common.testing import make_drink, make_store, make_user, make_world
from users import roles
from users.tests.factories import make_rating

URL = "/api/v1/ai/drink-trends/"


class DrinkTrendsTests(TestCase):
    def setUp(self):
        cache.clear()
        self.world = make_world()
        self.store = self.world.store
        self.d = self.world.drinks
        i = self.world.ingredients
        self.manager = make_staff(self.store)
        self.alice = make_user(self.store)
        self.today = store_today(self.store)
        self.custom = make_drink("My Mix", [(i["sprite"], 12), (i["lime"], 2)], source="manual", price="4.00")
        self.ai = make_drink("AI Mix", [(i["coke"], 12), (i["cherry"], 2)], source="ai_generated", price="4.50")
        make_counted_order(self.alice, self.store, self.d["cherry_sprite"], quantity=3)  # 3 x 3.00
        make_counted_order(self.alice, self.store, self.d["dirty_coke"])  # 1 x 3.50
        make_counted_order(self.alice, self.store, self.custom)
        make_counted_order(self.alice, self.store, self.ai, quantity=2)
        old = timezone.now() - timedelta(days=40)
        make_counted_order(self.alice, self.store, self.d["dirty_coke"], started_at=old, quantity=6)

    def report(self, caller=None, **kwargs):
        kwargs.setdefault("store_id", self.store.id)
        return services.get_drink_trends(caller or self.manager, **kwargs)

    def test_staff_report_by_orders_with_summary_rows(self):
        result = self.report()
        rows = result["drinks"]
        self.assertEqual(
            [(r["name"], r["rank"], r["quantity"]) for r in rows], [("Cherry Sprite", 1, 3), ("Dirty Coke", 2, 1)]
        )
        self.assertEqual(rows[0]["revenue"], Decimal("9.00"))
        custom, ai = result["summary"]
        self.assertEqual((custom["name"], custom["quantity"], custom["drinkCount"]), ("Custom drinks", 1, 1))
        self.assertEqual((ai["name"], ai["quantity"], ai["revenue"]), ("AI-generated drinks", 2, Decimal("9.00")))

    def test_sort_by_revenue_and_rating(self):
        self.assertEqual(self.report(sort_by="revenue")["drinks"][0]["name"], "Cherry Sprite")
        self.assertEqual(self.report(sort_by="rating")["drinks"], [])  # fewer than 5 ratings each
        for n in range(5):
            make_rating(make_user(self.store, f"rater{n}"), self.d["dirty_coke"], 5)
        rows = self.report(sort_by="rating")["drinks"]
        self.assertEqual(
            [(r["name"], r["averageRating"], r["ratingCount"]) for r in rows], [("Dirty Coke", Decimal("5.00"), 5)]
        )

    def test_dates_and_free_remakes(self):
        start = self.today - timedelta(days=45)
        rows = self.report(start_date=start, end_date=self.today - timedelta(days=35))["drinks"]
        self.assertEqual([(r["name"], r["quantity"]) for r in rows], [("Dirty Coke", 6)])
        original = make_counted_order(self.alice, self.store, self.d["dirty_coke"])
        remake = make_counted_order(self.alice, self.store, self.d["dirty_coke"], quantity=5)
        remake.original_order_id = original.id
        remake.total_price = remake.tax_amount = Decimal("0")  # remakes are free
        remake.save()
        coke = {r["name"]: r for r in self.report()["drinks"]}["Dirty Coke"]
        self.assertEqual(coke["quantity"], 2)  # the remake's 5 are not counted

    def test_logistics_managers_get_no_revenue(self):
        lou = make_staff(self.store, "lou", role=roles.LOGISTICS_MANAGER, region=self.store.region)
        result = self.report(lou)
        self.assertNotIn("revenue", result["drinks"][0])
        self.assertNotIn("revenue", result["summary"][0])
        with self.assertRaises(InvalidInput):
            self.report(lou, sort_by="revenue")

    def test_staff_without_a_store_covers_their_stores(self):
        boss = make_user(self.store, "boss", role=roles.SUPER_ADMIN)
        other = make_store("Logan North")
        from common.testing import stock

        for ing in self.world.ingredients.values():
            stock(other, ing)
        make_counted_order(self.alice, other, self.d["dirty_coke"], quantity=4)
        coke = {r["name"]: r for r in self.report(boss, store_id=None)["drinks"]}["Dirty Coke"]
        self.assertEqual(coke["quantity"], 5)

    def test_public_list_is_menu_drinks_with_names_and_ranks_only(self):
        for caller in (None, self.alice, make_staff(make_store("Logan North"), "olive")):
            with self.subTest(caller=caller):
                result = services.get_drink_trends(caller, self.store.id)
                self.assertEqual(
                    result,
                    {
                        "drinks": [
                            {"drinkId": self.d["cherry_sprite"].id, "name": "Cherry Sprite", "rank": 1},
                            {"drinkId": self.d["dirty_coke"].id, "name": "Dirty Coke", "rank": 2},
                        ]
                    },
                )

    def test_public_list_leaves_out_inactive_drinks_and_is_cached(self):
        drink = self.d["cherry_sprite"]
        drink.is_active = False
        drink.save()
        first = services.get_drink_trends(None, self.store.id)
        self.assertEqual([r["name"] for r in first["drinks"]], ["Dirty Coke"])
        make_counted_order(self.alice, self.store, self.d["dirty_coke"], quantity=6)
        self.assertEqual(services.get_drink_trends(None, self.store.id), first)  # cached for an hour

    def test_internal_callers_get_ids_and_ranks(self):
        rows = services.get_drink_trends(None, self.store.id, internal=True)
        self.assertEqual(
            rows, [{"drinkId": self.d["cherry_sprite"].id, "rank": 1}, {"drinkId": self.d["dirty_coke"].id, "rank": 2}]
        )

    def test_errors(self):
        cases = [
            (self.manager, {"sort_by": "likes"}, InvalidInput),
            (self.manager, {"limit": 0}, InvalidInput),
            (self.manager, {"start_date": self.today, "end_date": self.today - timedelta(days=1)}, InvalidInput),
            (None, {"store_id": None}, InvalidInput),
            (None, {"sort_by": "revenue"}, InvalidInput),
            (None, {"store_id": "00000000-0000-0000-0000-000000000000"}, NotFound),
        ]
        for caller, kwargs, error in cases:
            with self.subTest(kwargs=kwargs), self.assertRaises(error):
                services.get_drink_trends(caller, **{"store_id": self.store.id, **kwargs})

    def test_api(self):
        client = APIClient()
        res = client.get(URL, {"storeId": str(self.store.id), "sortBy": "orders", "limit": 1})
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(
            res.data, {"drinks": [{"drinkId": self.d["cherry_sprite"].id, "name": "Cherry Sprite", "rank": 1}]}
        )
        self.assertEqual(client.get(URL, {"storeId": str(self.store.id), "sortBy": "revenue"}).status_code, 400)
        client.force_authenticate(self.manager)
        res = client.get(URL, {"storeId": str(self.store.id), "sortBy": "revenue"})
        self.assertEqual(res.status_code, 200, res.data)
        self.assertIn("summary", res.data)
