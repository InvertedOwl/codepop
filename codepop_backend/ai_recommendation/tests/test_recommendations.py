"""GetRecommendations (LLD > AI Recommendation Module > AI Model)."""

from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from ai_recommendation import services
from ai_recommendation.tests.factories import like, make_counted_order
from catalog.models import Inventory
from catalog.services import record_inventory_change
from common.errors import InvalidInput, NotFound, NotPermitted
from common.testing import make_drink, make_user, make_world
from users import services as users_services
from users.models import Preference
from users.tests.factories import make_rating

URL = "/api/v1/ai/recommendations/"


class RecommendationTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.store = self.world.store
        self.i = i = self.world.ingredients
        self.d = self.world.drinks
        self.d["cherry_coke"] = make_drink("Cherry Coke", [(i["coke"], 12), (i["cherry"], 2)])
        self.d["lime_coke"] = make_drink("Lime Coke", [(i["coke"], 12), (i["lime"], 2)])
        self.d["vanilla_sprite"] = make_drink("Vanilla Sprite", [(i["sprite"], 12), (i["vanilla"], 2)])
        self.alice = make_user(self.store)
        self.bob = make_user(self.store, "bob")

    def recommend(self, user=None, **kwargs):
        user = user or self.alice
        return services.get_recommendations(user, user, self.store.id, **kwargs)

    def names(self, drinks):
        return [d["name"] for d in drinks]

    def test_drinks_are_scored_by_taste_and_say_why(self):
        like(self.alice, self.i["cherry"], self.i["sprite"], self.i["coke"])
        drinks = self.recommend()
        self.assertEqual(self.names(drinks)[:2], ["Cherry Coke", "Cherry Sprite"])
        self.assertEqual(drinks[0]["reason"], "Because you like Coke")
        self.assertIn("isAvailable", drinks[0])  # GetMenu() format
        self.assertIn("ingredients", drinks[0])

    def test_favorites_say_so(self):
        like(self.alice, self.i["cherry"], self.i["lime"])
        users_services.add_favorite_drink(self.alice, self.d["cherry_sprite"].id)
        reasons = {d["name"]: d["reason"] for d in self.recommend()}
        self.assertEqual(reasons["Cherry Sprite"], "One of your favorites")

    def test_excluded_out_of_stock_and_low_rated_drinks_are_left_out(self):
        like(self.alice, self.i["cherry"], self.i["coke"])
        like(self.alice, self.i["vanilla"], kind=Preference.DISLIKE)
        make_rating(self.alice, self.d["cherry_sprite"], 2)
        inv = Inventory.objects.get(store=self.store, ingredient=self.i["lime"])
        record_inventory_change(inv, -inv.quantity, "waste")
        self.assertEqual(self.names(self.recommend(limit=20)), ["Cherry Coke"])

    def test_inactive_drinks_are_left_out(self):
        like(self.alice, self.i["cherry"], self.i["coke"], self.i["sprite"])
        drink = self.d["cherry_coke"]
        drink.is_active = False
        drink.save()
        self.assertNotIn("Cherry Coke", self.names(self.recommend(limit=20)))

    def test_custom_drinks_from_order_history_are_candidates(self):
        i = self.i
        custom = make_drink("My Mix", [(i["sprite"], 12), (i["lime"], 2)], source="manual", created_by=self.alice)
        like(self.alice, self.i["lime"], self.i["sprite"])
        make_counted_order(self.alice, self.store, custom, started_at=timezone.now() - timedelta(days=20))
        self.assertIn("My Mix", self.names(self.recommend(limit=20)))

    def test_a_recent_order_loses_three_points(self):
        like(self.alice, self.i["cherry"], self.i["sprite"], self.i["coke"])
        ordered = timezone.now() - timedelta(days=12)
        make_counted_order(self.alice, self.store, self.d["cherry_coke"], started_at=ordered)
        # The day after the order Cherry Coke is penalized; ten days later it is back on top.
        next_day = self.names(self.recommend(now=ordered + timedelta(days=1)))
        later = self.names(self.recommend(now=ordered + timedelta(days=10)))
        self.assertLess(next_day.index("Cherry Sprite"), next_day.index("Cherry Coke"))
        self.assertLess(later.index("Cherry Coke"), later.index("Cherry Sprite"))

    def test_a_good_average_rating_adds_a_point_per_star_above_three(self):
        like(self.alice, self.i["cherry"], self.i["sprite"], self.i["coke"])
        self.assertEqual(self.names(self.recommend())[0], "Cherry Coke")  # tied, then by name
        make_rating(self.bob, self.d["cherry_sprite"], 5)
        self.assertEqual(self.names(self.recommend())[0], "Cherry Sprite")

    def test_at_most_half_are_drinks_ordered_before(self):
        like(self.alice, self.i["cherry"], self.i["sprite"], self.i["coke"])
        past = timezone.now() - timedelta(days=30)
        for key in ("cherry_coke", "cherry_sprite", "lime_coke", "dirty_coke"):
            make_counted_order(self.alice, self.store, self.d[key], started_at=past)
        drinks = self.recommend(limit=4)
        repeats = [n for n in self.names(drinks) if n in ("Cherry Coke", "Cherry Sprite", "Lime Coke", "Dirty Coke")]
        self.assertEqual(len(repeats), 2)
        self.assertEqual(self.names(drinks)[:2], ["Cherry Coke", "Cherry Sprite"])
        self.assertIn("Vanilla Sprite", self.names(drinks))

    def test_cold_start_ranks_by_popularity_at_the_store(self):
        for _ in range(3):
            make_counted_order(self.bob, self.store, self.d["lime_coke"])
        make_counted_order(self.bob, self.store, self.d["dirty_coke"])
        drinks = self.recommend(limit=2)
        self.assertEqual(self.names(drinks), ["Lime Coke", "Dirty Coke"])
        self.assertEqual(drinks[0]["reason"], "Popular at this store")

    def test_nothing_to_recommend_is_an_empty_list(self):
        for inv in Inventory.objects.filter(store=self.store, ingredient__category="soda"):
            record_inventory_change(inv, -inv.quantity, "waste")
        self.assertEqual(self.recommend(), [])

    def test_errors(self):
        with self.assertRaises(NotPermitted):
            services.get_recommendations(self.bob, self.alice, self.store.id)
        with self.assertRaises(NotPermitted):
            services.get_recommendations(None, self.alice, self.store.id)
        with self.assertRaises(NotFound):
            services.get_recommendations(self.alice, self.alice, "00000000-0000-0000-0000-000000000000")
        for limit in (0, 21):
            with self.subTest(limit=limit), self.assertRaises(InvalidInput):
                self.recommend(limit=limit)

    def test_api(self):
        client = APIClient()
        self.assertEqual(client.get(URL, {"storeId": str(self.store.id)}).status_code, 401)
        like(self.alice, self.i["cherry"], self.i["sprite"], self.i["coke"])
        client.force_authenticate(self.alice)
        res = client.get(URL, {"storeId": str(self.store.id), "limit": 2})
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual([d["name"] for d in res.data["drinks"]], ["Cherry Coke", "Cherry Sprite"])
        self.assertEqual(res.data["drinks"][0]["basePrice"], Decimal("3.00"))
        self.assertEqual(client.get(URL, {"storeId": str(self.store.id), "limit": 50}).status_code, 400)
