import random
from decimal import Decimal

from django.test import TestCase
from rest_framework.test import APIClient

from ai_recommendation import services
from catalog.models import Inventory
from catalog.services import record_inventory_change
from common.errors import Conflict
from common.testing import make_user, make_world
from users.models import Preference


class GenerateDrinkTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.store = self.world.store

    def test_guest_gets_a_valid_recipe_with_a_soda_and_a_syrup(self):
        for seed in range(10):
            recipe = services.generate_drink(None, self.store.id, rng=random.Random(seed))
            categories = [i["category"] for i in recipe["ingredients"]]
            self.assertEqual(categories.count("soda"), 1)
            self.assertIn(categories.count("syrup"), (1, 2))
            self.assertGreater(recipe["estimatedPrice"], 0)

    def test_disliked_and_out_of_stock_ingredients_are_never_used(self):
        user = make_user(self.store)
        Preference(user=user, ingredient=self.world.ingredients["vanilla"], preference_type="dislike").save()
        inv = Inventory.objects.get(store=self.store, ingredient=self.world.ingredients["lime"])
        record_inventory_change(inv, Decimal("-100"), "waste")
        for seed in range(20):
            names = {
                i["name"] for i in services.generate_drink(user, self.store.id, rng=random.Random(seed))["ingredients"]
            }
            self.assertNotIn("Vanilla", names)
            self.assertNotIn("Lime", names)

    def test_liked_syrups_seed_the_drink_for_users_with_history(self):
        user = make_user(self.store)
        for name in ("cherry", "coke", "sprite"):
            Preference(user=user, ingredient=self.world.ingredients[name], preference_type="like").save()
        recipe = services.generate_drink(user, self.store.id, rng=random.Random(1))
        self.assertIn("Cherry", recipe["reason"])

    def test_not_enough_stock(self):
        for inv in Inventory.objects.filter(store=self.store, ingredient__category="syrup"):
            record_inventory_change(inv, -inv.quantity, "waste")
        with self.assertRaises(Conflict):
            services.generate_drink(None, self.store.id)

    def test_api_returns_a_recipe_and_saves_nothing(self):
        from catalog.models import Drink

        before = Drink.objects.count()
        res = APIClient().post("/api/v1/ai/generate-drink/", {"storeId": str(self.store.id)})
        self.assertEqual(res.status_code, 200, res.data)
        self.assertIn("reason", res.data)
        self.assertEqual(Drink.objects.count(), before)
