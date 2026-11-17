from decimal import Decimal

from django.conf import settings
from django.test import TestCase
from rest_framework.test import APIClient

from catalog.models import Inventory
from catalog.services import record_inventory_change, store_today
from catalog.tests.factories import NEW_YORK, hub_stock, make_hub, make_logistics, make_region, make_staff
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


class InventoryAndShipmentApiTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.store = self.world.store
        self.coke = self.world.ingredients["coke"]
        self.hub = make_hub(self.world.region)
        hub_stock(self.hub, self.coke, 100)
        self.manager = make_staff(self.store, "mgr", roles.MANAGER)
        self.logistics = make_logistics(self.store, self.world.region)
        self.client = APIClient()

    def as_user(self, user):
        self.client.force_authenticate(user)
        return self.client

    def test_manager_records_waste(self):
        url = f"/api/v1/stores/{self.store.id}/inventory/"
        body = {"ingredientId": str(self.coke.id), "changeAmount": "-4.5", "reason": "waste"}
        res = self.as_user(self.manager).post(url, body, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.json()["quantity"], "95.50")  # quantities are strings, like money

    def test_guests_cannot_change_stock(self):
        url = f"/api/v1/stores/{self.store.id}/inventory/"
        res = self.client.post(url, {"ingredientId": str(self.coke.id), "changeAmount": "5", "reason": "restock"})
        self.assertEqual((res.status_code, res.data["error"]["code"]), (403, "not_permitted"))

    def test_shipment_from_plan_to_delivery(self):
        body = {
            "storeId": str(self.store.id),
            "supplyHubId": str(self.hub.id),
            "scheduledDate": store_today(self.store).isoformat(),
            "items": [{"ingredientId": str(self.coke.id), "quantity": "25"}],
        }
        created = self.as_user(self.logistics).post("/api/v1/shipments/", body, format="json")
        self.assertEqual(created.status_code, 201, created.data)
        status_url = f"/api/v1/shipments/{created.data['id']}/status/"
        sent = self.client.post(status_url, {"status": "in_transit"}, format="json")
        self.assertEqual(sent.data["status"], "in_transit")
        refused = self.client.post(status_url, {"status": "delivered"}, format="json")
        self.assertEqual(refused.status_code, 403)
        delivered = self.as_user(self.manager).post(status_url, {"status": "delivered"}, format="json")
        self.assertEqual(delivered.data["status"], "delivered")
        stock = self.client.get(f"/api/v1/stores/{self.store.id}/inventory/", {"ingredientIds": str(self.coke.id)})
        self.assertEqual(stock.data["ingredients"][0]["quantity"], Decimal("125"))

    def test_shipment_too_far_is_a_400_with_a_code(self):
        far = make_hub(make_region("B"), "New York Supply Hub", NEW_YORK)
        body = {
            "storeId": str(self.store.id),
            "supplyHubId": str(far.id),
            "scheduledDate": "2099-01-01",
            "items": [{"ingredientId": str(self.coke.id), "quantity": "1"}],
        }
        res = self.as_user(self.logistics).post("/api/v1/shipments/", body, format="json")
        self.assertEqual((res.status_code, res.data["error"]["code"]), (400, "hub_too_far"))

    def test_manager_requests_supplies(self):
        url = f"/api/v1/stores/{self.store.id}/supply-requests/"
        body = {"items": [{"ingredientId": str(self.coke.id), "quantity": "40"}], "notes": "Weekend rush"}
        res = self.as_user(self.manager).post(url, body, format="json")
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["logisticsManagersNotified"], 1)
        self.assertEqual(self.as_user(self.logistics).post(url, body, format="json").status_code, 403)

    def test_dashboard_reads(self):
        locations = self.as_user(self.logistics).get("/api/v1/supply/locations/")
        self.assertEqual(locations.status_code, 200, locations.data)
        self.assertEqual([h["name"] for h in locations.data["hubs"]], ["Logan Supply Hub"])
        hub = self.client.get(f"/api/v1/supply/hubs/{self.hub.id}/inventory/")
        self.assertEqual(hub.json()["items"][0]["available"], "100.00")
        preview = self.client.post(
            "/api/v1/shipments/",
            {
                "storeId": str(self.store.id),
                "supplyHubId": str(self.hub.id),
                "scheduledDate": store_today(self.store).isoformat(),
                "items": [{"ingredientId": str(self.coke.id), "quantity": "10"}],
                "preview": True,
            },
            format="json",
        )
        self.assertEqual((preview.status_code, preview.data["preview"]), (200, True))
        self.assertEqual(self.client.get("/api/v1/shipments/", {"status": "planned"}).data["shipments"], [])

    def test_manager_checks_for_shortages(self):
        url = f"/api/v1/stores/{self.store.id}/forecasted-shortages/"
        res = self.as_user(self.manager).post(url, {"daysAhead": 5}, format="json")
        self.assertEqual((res.status_code, res.data["error"]["code"]), (404, "no_forecast"))
