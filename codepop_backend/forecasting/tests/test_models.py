from datetime import date

from django.db import IntegrityError, transaction
from django.test import TestCase

from common.csv import start_import
from common.models import CsvImport
from common.testing import make_world
from forecasting.models import SupplyUsageRecord


class SupplyUsageRecordConstraintTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.csv_import = start_import(None, CsvImport.SUPPLY_USAGE, "usage.csv")

    def record(self, **fields):
        values = {
            "csv_import": self.csv_import,
            "store": self.world.store,
            "ingredient": self.world.ingredients["coke"],
            "date": date(2026, 11, 1),
            "quantity_used": 12,
        }
        values.update(fields)
        return SupplyUsageRecord(**values)

    def test_one_row_per_store_item_and_day_with_a_deterministic_id(self):
        first = self.record()
        first.save()
        self.assertEqual(
            first.id,
            SupplyUsageRecord.deterministic_id_for(
                self.world.store.id, self.world.ingredients["coke"].id, date(2026, 11, 1)
            ),
        )
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.record(quantity_used=3).save()

    def test_quantity_used_is_not_negative(self):
        self.record(quantity_used=0).save()
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.record(date=date(2026, 11, 2), quantity_used=-1).save()

    def test_imports_with_records_cannot_be_deleted(self):
        self.record().save()
        with self.assertRaises(IntegrityError), transaction.atomic():
            CsvImport.objects.filter(id=self.csv_import.id).delete()
