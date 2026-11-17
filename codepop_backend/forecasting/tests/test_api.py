from datetime import timedelta

from django.test import TestCase
from rest_framework.test import APIClient

from catalog.services import store_today
from catalog.tests.factories import make_logistics
from common.testing import make_world
from forecasting.tests.factories import usage_csv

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

    def test_missing_file_is_a_400(self):
        res = self.client.post(URL, {}, format="multipart")
        self.assertEqual((res.status_code, res.data["error"]["code"]), (400, "no_file"))

    def test_guests_must_sign_in(self):
        res = APIClient().post(URL, {"file": usage_csv([])}, format="multipart")
        self.assertEqual(res.status_code, 401)
