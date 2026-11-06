from decimal import Decimal

from django.conf import settings
from django.test import TestCase
from rest_framework.test import APIClient

from catalog.models import Inventory
from catalog.services import record_inventory_change
from common.testing import make_user, make_world
from users import roles


class CatalogApiTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.client = APIClient()

    def test_menu_marks_drinks_unavailable_when_an_ingredient_is_out(self):
        inv = Inventory.objects.get(store=self.world.store, ingredient=self.world.ingredients["cherry"])
        record_inventory_change(inv, Decimal("-100"), "waste")
        res = self.client.get("/api/v1/catalog/menu/", {"storeId": str(self.world.store.id)})
        availability = {d["name"]: d["isAvailable"] for d in res.data["drinks"]}
        self.assertEqual(availability, {"Cherry Sprite": False, "Dirty Coke": True})
        self.assertEqual(res.json()["drinks"][0]["basePrice"], "3.00")  # money is a string

    def test_ingredients_grouped_by_category(self):
        res = self.client.get("/api/v1/catalog/ingredients/", {"category": "syrup"})
        self.assertEqual([i["name"] for i in res.data["ingredients"]["syrup"]], ["Cherry", "Lime", "Vanilla"])

    def test_create_drink_prices_on_the_server(self):
        i = self.world.ingredients
        body = {
            "size": "large",
            "iceLevel": "light",
            "basePrice": "0.01",  # ignored
            "ingredients": [
                {"ingredientId": str(i["coke"].id), "amount": "24"},
                {"ingredientId": str(i["vanilla"].id), "amount": "3"},
            ],
        }
        res = self.client.post("/api/v1/catalog/drinks/", body, format="json")
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual((res.data["name"], res.data["basePrice"]), ("Coke + Vanilla", Decimal("3.50")))

    def test_create_drink_needs_a_soda_and_no_duplicates(self):
        i = self.world.ingredients
        no_soda = {
            "size": "small",
            "iceLevel": "none",
            "ingredients": [{"ingredientId": str(i["vanilla"].id), "amount": 1}],
        }
        self.assertEqual(
            self.client.post("/api/v1/catalog/drinks/", no_soda, format="json").data["error"]["code"], "no_soda"
        )
        dup = {**no_soda, "ingredients": [{"ingredientId": str(i["coke"].id), "amount": 1}] * 2}
        res = self.client.post("/api/v1/catalog/drinks/", dup, format="json")
        self.assertEqual(res.data["error"]["code"], "duplicate_ingredient")

    def test_inventory_quantities_only_for_staff_of_the_store(self):
        url = f"/api/v1/stores/{self.world.store.id}/inventory/"
        public = self.client.get(url).data["ingredients"][0]
        self.assertNotIn("quantity", public)
        manager = make_user(self.world.store, "mgr", role=roles.MANAGER)
        manager.staff_assignments.create(store=self.world.store, origin_node_id=settings.NODE_ID, version=1)
        self.client.force_authenticate(manager)
        self.assertIn("quantity", self.client.get(url).data["ingredients"][0])

    def test_unknown_store_is_a_404(self):
        res = self.client.get("/api/v1/catalog/menu/", {"storeId": "00000000-0000-4000-8000-000000000999"})
        self.assertEqual((res.status_code, res.data["error"]["code"]), (404, "store_not_found"))

    def test_menu_can_look_up_custom_drinks_by_id(self):
        i = self.world.ingredients
        body = {
            "size": "small",
            "iceLevel": "none",
            "ingredients": [{"ingredientId": str(i["sprite"].id), "amount": 12}],
        }
        custom = self.client.post("/api/v1/catalog/drinks/", body, format="json").data
        res = self.client.get(
            "/api/v1/catalog/menu/", {"storeId": str(self.world.store.id), "drinkIds": str(custom["id"])}
        )
        self.assertEqual([d["id"] for d in res.data["drinks"]], [custom["id"]])
        self.assertTrue(res.data["drinks"][0]["isAvailable"])
