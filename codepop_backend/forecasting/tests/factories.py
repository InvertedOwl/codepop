"""Test data for the forecasting app (common/testing.py is frozen)."""

import csv
import io
from datetime import timedelta
from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile

from catalog.services import store_today
from common.csv import finish_import, start_import
from common.models import CsvImport
from forecasting.models import SupplyUsageRecord
from forecasting.services import SUPPLY_USAGE_HEADER


def usage_csv(rows, *, header=SUPPLY_USAGE_HEADER, name="usage.csv"):
    """An uploaded supply usage CSV. `rows` are (store_address, supply_item, date, quantity_used)."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(rows)
    return SimpleUploadedFile(name, out.getvalue().encode(), content_type="text/csv")


def add_usage(store, ingredient, *, days=90, per_day=10, by_weekday=None):
    """Imported usage history for the `days` days before today: `per_day` each day, or
    `by_weekday[weekday]` where given (Monday is 0). Returns the CsvImport the rows belong to."""
    csv_import = finish_import(start_import(None, CsvImport.SUPPLY_USAGE, "history.csv"), [])
    today = store_today(store)
    records = []
    for n in range(1, days + 1):
        day = today - timedelta(days=n)
        quantity = (by_weekday or {}).get(day.weekday(), per_day)
        record = SupplyUsageRecord(
            csv_import=csv_import, store=store, ingredient=ingredient, date=day, quantity_used=Decimal(quantity)
        )
        record.id = SupplyUsageRecord.deterministic_id_for(store.id, ingredient.id, day)
        record.stamp_sync_fields()
        records.append(record)
    SupplyUsageRecord.objects.bulk_create(
        records,
        update_conflicts=True,
        unique_fields=["store", "ingredient", "date"],
        update_fields=["quantity_used", "csv_import"],
    )
    return csv_import
