from datetime import timedelta

from django.test import TestCase
from rest_framework.test import APIClient

from catalog.services import store_today
from catalog.tests.factories import make_hub, make_logistics
from common.testing import make_world
from forecasting.tests.factories import add_usage, usage_csv

URL = "/api/v1/forecasting/supply-usage-imports/"


class SupplyUsageImportApiTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.client = APIClient()
        self.client.force_authenticate(make_logistics(self.world.store, self.world.region))
        self.day = (store_today(self.world.store) - timedelta(days=1)).isoformat()

    def test_upload_a_file(self):
        upload = usage_csv([(self.world.store.address, "Coke", self.day, "18")])
        res = self.client.post(URL, {"file": upload}, format="multipart")
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual((res.data["status"], res.data["rowsWritten"]), ("succeeded", 1))

    def test_row_errors_come_back_in_the_import_not_as_a_request_error(self):
        upload = usage_csv([(self.world.store.address, "Coke", self.day, "-2")])
        res = self.client.post(URL, {"file": upload}, format="multipart")
        self.assertEqual(res.status_code, 201)
        self.assertEqual(
            res.json()["errors"][0],
            {"line": 2, "field": "quantity_used", "message": res.json()["errors"][0]["message"]},
        )
        self.assertEqual(res.data["status"], "failed")

    def test_the_app_sends_the_file_as_text(self):
        content = f'store_address,supply_item,date,quantity_used\n"{self.world.store.address}",Coke,{self.day},18\n'
        res = self.client.post(URL, {"fileName": "usage.csv", "content": content}, format="json")
        self.assertEqual((res.status_code, res.data["rowsWritten"]), (201, 1))
        res = self.client.post(URL, {"fileName": "usage.txt", "content": content}, format="json")
        self.assertEqual((res.status_code, res.data["error"]["code"]), (400, "not_csv"))

    def test_missing_file_is_a_400(self):
        res = self.client.post(URL, {}, format="multipart")
        self.assertEqual((res.status_code, res.data["error"]["code"]), (400, "no_file"))

    def test_guests_must_sign_in(self):
        res = APIClient().post(URL, {"file": usage_csv([])}, format="multipart")
        self.assertEqual(res.status_code, 401)


class ForecastAndScheduleApiTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.store = self.world.store
        self.coke = self.world.ingredients["coke"]
        self.hub = make_hub(self.world.region)
        add_usage(self.store, self.coke, days=90, per_day=10)
        self.client = APIClient()
        self.client.force_authenticate(make_logistics(self.store, self.world.region))

    def test_start_a_forecast_then_read_it(self):
        res = self.client.post("/api/v1/forecasting/forecast-runs/", {"storeIds": [str(self.store.id)]}, format="json")
        self.assertEqual(res.status_code, 202, res.data)
        res = self.client.get(
            "/api/v1/forecasting/forecasts/", {"storeId": str(self.store.id), "ingredientIds": str(self.coke.id)}
        )
        self.assertEqual(res.status_code, 200, res.data)
        coke = res.json()["items"][0]
        self.assertEqual((coke["name"], coke["totalPredicted"], len(coke["periods"])), ("Coke", "300.00", 30))

    def test_bad_grouping_is_a_400(self):
        res = self.client.get("/api/v1/forecasting/forecasts/", {"groupBy": "year"})
        self.assertEqual((res.status_code, res.data["error"]["code"]), (400, "group_by_invalid"))

    def test_schedule_create_update_list_delete(self):
        body = {
            "storeId": str(self.store.id),
            "ingredientId": str(self.coke.id),
            "supplyHubId": str(self.hub.id),
            "quantity": "60",
            "frequency": "weekly",
        }
        created = self.client.post("/api/v1/forecasting/supply-schedules/", body, format="json")
        self.assertEqual(created.status_code, 201, created.data)
        detail = f"/api/v1/forecasting/supply-schedules/{created.data['schedule']['id']}/"
        updated = self.client.put(detail, {**body, "quantity": "75"}, format="json")
        self.assertEqual(updated.json()["schedule"]["quantity"], "75.00")
        listed = self.client.get("/api/v1/forecasting/supply-schedules/", {"storeId": str(self.store.id)})
        self.assertEqual(len(listed.data["schedules"]), 1)
        self.assertEqual(self.client.delete(detail).data, {"deleted": True})
        self.assertEqual(self.client.get("/api/v1/forecasting/supply-schedules/").data["schedules"], [])
