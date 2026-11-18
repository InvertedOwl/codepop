"""ImportSupplyUsageCSV: one test per LLD error, the happy path, re-imports, scope, and the
10,000-rows-in-2-seconds requirement."""

import os
import time
from datetime import timedelta
from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

from catalog.services import store_today
from catalog.tests.factories import make_logistics, make_region, make_staff, make_super_admin
from common.errors import InvalidInput, NotPermitted
from common.models import CsvImport
from common.testing import make_store, make_user, make_world
from forecasting.models import SupplyUsageRecord
from forecasting.services import import_supply_usage_csv
from forecasting.tests.factories import usage_csv
from users import roles


class ImportSupplyUsageTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.store = self.world.store
        self.address = self.store.address
        self.logistics = make_logistics(self.store, self.world.region)
        self.today = store_today(self.store)
        self.day = (self.today - timedelta(days=1)).isoformat()

    def run_import(self, rows, caller=None, **kwargs):
        return import_supply_usage_csv(caller or self.logistics, usage_csv(rows, **kwargs))

    def assertErrors(self, result, expected):  # noqa: N802 - unittest naming
        self.assertEqual(result["status"], "failed")
        self.assertEqual([(e["line"], e["field"]) for e in result["errors"]], expected)
        self.assertEqual(result["rowsWritten"], 0)
        self.assertFalse(SupplyUsageRecord.objects.exists())

    def test_good_file_is_saved(self):
        rows = [
            (self.address, "Coke", self.day, "120.5"),
            (self.address, "vanilla", self.day, "14"),  # names ignore case
            (self.address, "Coke", (self.today - timedelta(days=3)).isoformat(), "0"),
        ]
        result = self.run_import(rows, name="november.csv")
        self.assertEqual((result["status"], result["rowsRead"], result["rowsWritten"]), ("succeeded", 3, 3))
        self.assertEqual(result["fileName"], "november.csv")
        self.assertEqual([s["name"] for s in result["stores"]], ["Logan Main"])
        self.assertEqual([i["name"] for i in result["supplyItems"]], ["Coke", "Vanilla"])
        self.assertEqual(
            result["dateRange"], {"start": self.today - timedelta(days=3), "end": self.today - timedelta(days=1)}
        )
        record = SupplyUsageRecord.objects.get(ingredient=self.world.ingredients["coke"], date=self.day)
        self.assertEqual((record.quantity_used, record.csv_import_id), (Decimal("120.50"), result["id"]))
        self.assertEqual(CsvImport.objects.get(id=result["id"]).uploaded_by, self.logistics)

    def test_a_later_import_replaces_the_same_day(self):
        first = self.run_import([(self.address, "Coke", self.day, "10")])
        second = self.run_import([(self.address, "Coke", self.day, "12"), (self.address, "Sprite", self.day, "4")])
        record = SupplyUsageRecord.objects.get(ingredient=self.world.ingredients["coke"])
        self.assertEqual((record.quantity_used, record.csv_import_id), (Decimal("12"), second["id"]))
        self.assertNotEqual(first["id"], second["id"])
        self.assertEqual(SupplyUsageRecord.objects.count(), 2)

    def test_super_admin_can_import_for_any_store(self):
        other_region_store = make_store("Phoenix Central", make_region("F"))
        rows = [(other_region_store.address, "Coke", self.day, "3")]
        self.assertEqual(self.run_import(rows, caller=make_super_admin(self.store))["status"], "succeeded")

    # --- validation errors: the import fails with every problem and saves nothing --------------
    def test_each_bad_field_is_reported_by_line(self):
        rows = [
            (self.address, "Coke", self.day, "5"),  # line 2: fine
            ("9 Nowhere Rd", "Coke", self.day, "5"),  # line 3: unknown store
            (self.address, "Root Beer Foam", self.day, "5"),  # line 4: unknown item
            (self.address, "Coke", "11/01/2026", "5"),  # line 5: wrong date format
            (self.address, "Coke", (self.today + timedelta(days=2)).isoformat(), "5"),  # line 6: future
            (self.address, "Sprite", self.day, "-1"),  # line 7: negative
            (self.address, "Lime", self.day, "lots"),  # line 8: not a number
            ("9 Nowhere Rd", "Nope", "never", ""),  # line 9: everything wrong
        ]
        result = self.run_import(rows)
        self.assertErrors(
            result,
            [
                (3, "store_address"),
                (4, "supply_item"),
                (5, "date"),
                (6, "date"),
                (7, "quantity_used"),
                (8, "quantity_used"),
                (9, "date"),
                (9, "quantity_used"),
                (9, "store_address"),
                (9, "supply_item"),
            ],
        )
        self.assertEqual(result["rowsRead"], 8)
        self.assertEqual(CsvImport.objects.get(id=result["id"]).status, "failed")

    def test_same_store_item_and_day_twice(self):
        rows = [(self.address, "Coke", self.day, "5"), (self.address, "COKE", self.day, "6")]
        result = self.run_import(rows)
        self.assertErrors(result, [(3, "date")])
        self.assertIn("line 2", result["errors"][0]["message"])

    def test_stores_outside_the_callers_region(self):
        phoenix = make_store("Phoenix Central", make_region("F"))
        self.assertErrors(self.run_import([(phoenix.address, "Coke", self.day, "5")]), [(2, "store_address")])

    def test_inactive_items_and_closed_stores(self):
        lime = self.world.ingredients["lime"]
        lime.is_active = False
        lime.save()
        self.assertErrors(self.run_import([(self.address, "Lime", self.day, "5")]), [(2, "supply_item")])
        self.store.is_active = False
        self.store.save()
        self.assertErrors(self.run_import([(self.address, "Coke", self.day, "5")]), [(2, "store_address")])

    def test_row_with_the_wrong_number_of_values(self):
        upload = SimpleUploadedFile(
            "usage.csv", f'store_address,supply_item,date,quantity_used\n"{self.address}",Coke\n'.encode()
        )
        self.assertErrors(import_supply_usage_csv(self.logistics, upload), [(2, "")])

    # --- request errors: nothing at all is saved ---------------------------------------------
    def assertRefused(self, exc_class, code, upload, caller=None):  # noqa: N802
        with self.assertRaises(exc_class) as ctx:
            import_supply_usage_csv(caller or self.logistics, upload)
        self.assertEqual(ctx.exception.code, code)
        self.assertFalse(CsvImport.objects.exists())

    def test_no_file(self):
        self.assertRefused(InvalidInput, "no_file", None)

    def test_not_a_csv_file(self):
        self.assertRefused(InvalidInput, "not_csv", SimpleUploadedFile("usage.xlsx", b"PK\x03\x04"))

    def test_file_too_large(self):
        big = SimpleUploadedFile("usage.csv", b"x" * (5 * 1024 * 1024 + 1))
        self.assertRefused(InvalidInput, "file_too_large", big)

    def test_too_many_rows(self):
        rows = [(self.address, "Coke", "2020-01-01", "1")] * 10_001
        self.assertRefused(InvalidInput, "too_many_rows", usage_csv(rows))

    def test_header_missing_or_wrong(self):
        self.assertRefused(InvalidInput, "header_wrong", SimpleUploadedFile("usage.csv", b""))
        wrong = usage_csv([(self.address, "Coke", self.day, "5")], header=["store", "item", "date", "qty"])
        self.assertRefused(InvalidInput, "header_wrong", wrong)

    def test_caller_not_permitted(self):
        upload = usage_csv([(self.address, "Coke", self.day, "5")])
        for caller in (make_staff(self.store, "mgr", roles.MANAGER), make_user(self.store, "alice")):
            self.assertRefused(NotPermitted, "not_permitted", upload, caller)
        with self.assertRaises(NotPermitted):
            import_supply_usage_csv(None, upload)


class ImportSupplyUsagePerformanceTests(TestCase):
    """Requirements: process and validate files of up to 10,000 records within two seconds.

    The 2 s limit is checked on a developer machine. Shared CI runners (GitLab sets CI=true) are
    several times slower and vary from run to run, so CI checks a looser limit that still catches a
    real slow-down, such as a query per row.
    """

    LIMIT_SECONDS = 8.0 if os.environ.get("CI") else 2.0

    def test_ten_thousand_rows_in_under_two_seconds(self):
        world = make_world()
        logistics = make_logistics(world.store, world.region)
        today = store_today(world.store)
        names = [i.name for i in world.ingredients.values()]  # 6 items x 1,667 days = 10,002
        rows = [
            (world.store.address, name, (today - timedelta(days=day + 1)).isoformat(), f"{day % 50}.25")
            for day in range(1667)
            for name in names
        ][:10_000]
        upload = usage_csv(rows)

        started = time.perf_counter()
        result = import_supply_usage_csv(logistics, upload)
        elapsed = time.perf_counter() - started

        self.assertEqual((result["status"], result["rowsWritten"]), ("succeeded", 10_000))
        self.assertEqual(SupplyUsageRecord.objects.count(), 10_000)
        self.assertLess(elapsed, self.LIMIT_SECONDS, f"10,000-row import took {elapsed:.2f} s")

        # A second import of the same file updates every row in place, just as fast.
        started = time.perf_counter()
        import_supply_usage_csv(logistics, usage_csv(rows))
        elapsed = time.perf_counter() - started
        self.assertLess(elapsed, self.LIMIT_SECONDS, f"10,000-row re-import took {elapsed:.2f} s")
        self.assertEqual(SupplyUsageRecord.objects.count(), 10_000)
