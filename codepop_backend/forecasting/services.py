"""Supply Forecasting Module services (LLD > Supply Forecasting Module).

Import service:    import_supply_usage_csv
Forecast service:  TODO(Sprint 2): RunSupplyForecast, GetSupplyForecast, and the supply schedule functions
"""

from django.db import transaction

from catalog.models import Ingredient
from catalog.services import store_today
from common.csv import error, finish_import, read_csv, start_import, validate_rows
from common.errors import NotPermitted
from common.models import CsvImport
from users import roles
from users.models import Store

from .models import SupplyUsageRecord
from .serializers import SupplyUsageRowSerializer

SUPPLY_USAGE_HEADER = ["store_address", "supply_item", "date", "quantity_used"]
BULK_BATCH_SIZE = 2000


def _row_context(caller) -> dict:
    """Lookups for SupplyUsageRowSerializer, built once per file so each row is checked in memory."""
    stores = Store.objects.filter(is_active=True)
    if caller.role == roles.LOGISTICS_MANAGER:
        stores = stores.filter(region_id=caller.region_id)
    by_address = {}
    for store in stores:
        by_address.setdefault(" ".join(store.address.split()).lower(), []).append(store)
    return {
        "stores": by_address,
        "ingredients": {i.name.lower(): i for i in Ingredient.objects.filter(is_active=True)},
        "today": {store.id: store_today(store) for found in by_address.values() for store in found},
    }


def _duplicate_errors(valid) -> list:
    """LLD step 2: the same (store, supply item, date) may not appear twice in one file."""
    first_line, errors = {}, []
    for line, row in valid:
        key = (row["store_address"].id, row["supply_item"].id, row["date"])
        if key in first_line:
            errors.append(
                error(line, "date", f"This store, supply item, and date are already on line {first_line[key]}.")
            )
        else:
            first_line[key] = line
    return errors


def _save_records(csv_import, valid) -> list:
    """LLD step 4: one SupplyUsageRecord per row; a later import replaces quantityUsed for the same day."""
    records = []
    for _, row in valid:
        record = SupplyUsageRecord(
            csv_import=csv_import,
            store=row["store_address"],
            ingredient=row["supply_item"],
            date=row["date"],
            quantity_used=row["quantity_used"],
        )
        # bulk_create skips save(), so set the deterministic id and sync fields here.
        record.id = SupplyUsageRecord.deterministic_id_for(record.store_id, record.ingredient_id, record.date)
        record.stamp_sync_fields()
        records.append(record)
    SupplyUsageRecord.objects.bulk_create(
        records,
        batch_size=BULK_BATCH_SIZE,
        update_conflicts=True,
        unique_fields=["store", "ingredient", "date"],
        update_fields=["quantity_used", "csv_import", "updated_at", "version", "origin_node"],
    )
    # TODO(Sprint 2, Dev A): bulk writes skip SyncedModel.save(); they need the outbox's bulk helper.
    return records


def import_to_dict(csv_import, *, rows_read, records=()) -> dict:
    stores = {r.store_id: r.store for r in records}
    items = {r.ingredient_id: r.ingredient for r in records}
    dates = [r.date for r in records]
    return {
        "id": csv_import.id,
        "status": csv_import.status,
        "fileName": csv_import.file_name,
        "createdAt": csv_import.created_at,
        "rowsRead": rows_read,
        "rowsWritten": len(records),
        "stores": sorted(({"id": s.id, "name": s.name} for s in stores.values()), key=lambda s: s["name"]),
        "supplyItems": sorted(
            ({"id": i.id, "name": i.name, "unit": i.unit} for i in items.values()), key=lambda i: i["name"]
        ),
        "dateRange": {"start": min(dates), "end": max(dates)} if dates else None,
        "errors": csv_import.errors or [],
    }


def import_supply_usage_csv(caller, upload) -> dict:
    """LLD ImportSupplyUsageCSV.

    File problems (no file, not CSV, too big, wrong header) raise InvalidInput and save nothing.
    Row problems fail the import and are returned in its `errors` as {line, field, message};
    nothing else is saved. Otherwise every row is saved, and the import succeeds.
    """
    if caller is None or caller.role not in (roles.LOGISTICS_MANAGER, roles.SUPER_ADMIN):
        raise NotPermitted("Only logistics managers can import supply usage.")
    with transaction.atomic():
        csv_import = start_import(caller, CsvImport.SUPPLY_USAGE, getattr(upload, "name", None))
        rows, errors = read_csv(upload, SUPPLY_USAGE_HEADER)  # raises (and rolls back) for file problems
        rows_read = len(rows) + len(errors)
        valid, row_errors = validate_rows(rows, SupplyUsageRowSerializer, context=_row_context(caller))
        errors += row_errors + _duplicate_errors(valid)
        if errors:
            return import_to_dict(finish_import(csv_import, errors), rows_read=rows_read)
        records = _save_records(csv_import, valid)
        finish_import(csv_import, [])
    # TODO(Sprint 2): queue RunSupplyForecast() for the file's stores and items, with ImportID = this import.
    return import_to_dict(csv_import, rows_read=rows_read, records=records)
