"""Supply Forecasting Module services (LLD > Supply Forecasting Module).

Import service:    import_supply_usage_csv
Forecast service:  run_supply_forecast (+ start_supply_forecast, which queues it), get_supply_forecast,
                   save_supply_schedule, get_supply_schedules, delete_supply_schedule
For the Inventory service (catalog): has_forecast, predicted_run_out_dates
Supply hub job:    create_scheduled_shipments (CreateShipment's nightly run for SupplySchedules)
"""

import calendar
import logging
from collections import defaultdict
from datetime import date, timedelta
from decimal import ROUND_UP, Decimal
from zoneinfo import ZoneInfo

from django.db import transaction
from django.db.models import Max, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone

from catalog.models import Ingredient, Inventory, InventoryUsage, Shipment, ShipmentItem
from catalog.services import (
    MAX_HUB_DISTANCE_MILES,
    as_date,
    as_quantity,
    as_uuid,
    create_shipment,
    get_active_store,
    store_today,
)
from common import events
from common.csv import error, finish_import, read_csv, start_import, validate_rows
from common.errors import Conflict, InvalidInput, NotFound, NotPermitted, ProviderUnavailable, ServiceError
from common.geo import haversine_miles
from common.models import CsvImport
from common.outbox import CREATE, record_changes
from common.sync import delete_synced
from users import roles
from users.models import Store, SupplyHub
from users.scope import is_staff_for_store, stores_for

from . import baseline
from .models import SupplyForecast, SupplySchedule, SupplyUsageRecord
from .serializers import SupplyUsageRowSerializer

logger = logging.getLogger("codepop.forecasting")

SUPPLY_USAGE_HEADER = ["store_address", "supply_item", "date", "quantity_used"]
BULK_BATCH_SIZE = 2000
ZERO = Decimal("0")
CENT = Decimal("0.01")
FREQUENCY_DAYS = {
    SupplySchedule.DAILY: 1,
    SupplySchedule.WEEKLY: 7,
    SupplySchedule.BIWEEKLY: 14,
    SupplySchedule.MONTHLY: 30,  # for suggested quantities; delivery dates use calendar months
}
FREQUENCIES = list(FREQUENCY_DAYS)
PERIOD_NAMES = {"daily": "day", "weekly": "week", "biweekly": "two weeks", "monthly": "month"}


# --- who may see and plan what -------------------------------------------------------------------
def _can_plan_for(caller, store) -> bool:
    """A logistics_manager for the store's region, or a super_admin."""
    if caller is None:
        return False
    if caller.role == roles.SUPER_ADMIN:
        return True
    return caller.role == roles.LOGISTICS_MANAGER and caller.region_id == store.region_id


def _can_view(caller, store) -> bool:
    """A planner, or a manager or admin for the store."""
    if _can_plan_for(caller, store):
        return True
    return caller is not None and caller.role in (roles.MANAGER, roles.ADMIN) and is_staff_for_store(caller, store.id)


def _viewable_stores(caller, store_id=None) -> list:
    """The store asked for, or every store the caller covers: their region (logistics_manager),
    their stores (manager, admin), or every store (super_admin)."""
    if caller is None or caller.role not in (roles.LOGISTICS_MANAGER, roles.MANAGER, roles.ADMIN, roles.SUPER_ADMIN):
        raise NotPermitted("Only staff can see supply forecasts and schedules.")
    if store_id:
        store = get_active_store(store_id)
        if not _can_view(caller, store):
            raise NotPermitted("You can only see forecasts and schedules for your own stores.")
        return [store]
    stores = Store.objects.filter(is_active=True)
    if caller.role == roles.LOGISTICS_MANAGER:
        stores = stores.filter(region_id=caller.region_id)
    elif caller.role != roles.SUPER_ADMIN:
        stores = stores.filter(id__in=stores_for(caller))
    return list(stores.order_by("name"))


def _ingredients(ingredient_ids) -> list | None:
    """Check that every id is an ingredient; None when no filter was given."""
    if not ingredient_ids:
        return None
    ids = {as_uuid(i) for i in ingredient_ids}
    found = list(Ingredient.objects.filter(id__in=ids - {None}))
    if None in ids or len(found) != len(ids):
        raise NotFound("One of those supply items was not found.", code="ingredient_not_found")
    return found


# --- ImportSupplyUsageCSV ------------------------------------------------------------------------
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
    record_changes(records, CREATE)  # bulk_create skips save(); the receiver treats it as an upsert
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
    nothing else is saved. Otherwise every row is saved, the import succeeds, and a forecast is queued
    for the file's stores and items.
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
        # LLD step 6: forecast the file's stores and items once the import is saved.
        store_ids = sorted({str(r.store_id) for r in records})
        ingredient_ids = sorted({str(r.ingredient_id) for r in records})
        import_id = str(csv_import.id)
        transaction.on_commit(lambda: _queue_forecast(store_ids, ingredient_ids, import_id))
    return import_to_dict(csv_import, rows_read=rows_read, records=records)


# --- RunSupplyForecast ---------------------------------------------------------------------------
def _queue_forecast(store_ids, ingredient_ids=None, import_id=None) -> bool:
    """Queue tasks.run_supply_forecast. False (and logged) if the job queue can't be reached."""
    from . import tasks  # tasks imports this module

    try:
        tasks.run_supply_forecast.delay(store_ids=store_ids, ingredient_ids=ingredient_ids, import_id=import_id)
    except Exception:  # noqa: BLE001 - a queue outage must not fail an import; the nightly run catches up
        logger.exception("Could not queue a supply forecast for stores %s", store_ids)
        return False
    return True


def _forecast_stores(caller, store_ids=None) -> list:
    """LLD RunSupplyForecast permissions. `caller` None is the supply hub node's own run."""
    if caller is not None and caller.role not in (roles.LOGISTICS_MANAGER, roles.SUPER_ADMIN):
        raise NotPermitted("Only logistics managers can run supply forecasts.")
    if store_ids:
        stores = [get_active_store(store_id) for store_id in store_ids]
        if caller is not None and not all(_can_plan_for(caller, store) for store in stores):
            raise NotPermitted("You can only forecast the stores in your region.")
        return stores
    found = Store.objects.filter(is_active=True)
    if caller is not None and caller.role == roles.LOGISTICS_MANAGER:
        found = found.filter(region_id=caller.region_id)
    # TODO(Sprint 2, sync): the supply hub node forecasts only the stores in its own region.
    return list(found.order_by("name"))


def start_supply_forecast(caller, store_ids=None, ingredient_ids=None) -> dict:
    """The supply dashboard's "run forecast" button: checks the caller, then queues RunSupplyForecast
    in the Celery worker. Fitting never runs inside an app request (LLD Supply Forecasting Module)."""
    stores = _forecast_stores(caller, store_ids)
    ingredients = _ingredients(ingredient_ids)
    store_ids = [str(s.id) for s in stores]
    ingredient_ids = [str(i.id) for i in ingredients] if ingredients else None
    if not _queue_forecast(store_ids, ingredient_ids):
        raise ProviderUnavailable("Forecasts can't be started right now. Please try again in a few minutes.")
    return {"queued": True, "storeIds": store_ids, "ingredientIds": ingredient_ids}


def _fill_gaps(by_day: dict) -> dict:
    """Every day from the first to the last day with data; a missing day used nothing."""
    first, last = min(by_day), max(by_day)
    return {
        first + timedelta(days=n): by_day.get(first + timedelta(days=n), ZERO) for n in range((last - first).days + 1)
    }


def usage_history(store, ingredient_ids) -> dict:
    """LLD RunSupplyForecast step 1: {ingredient id: {day: quantity used}} before today at the store.

    Imported SupplyUsageRecords, then the store's own `order` and `waste` InventoryUsage added up per
    local day. On a day that has both, the store's own record is used.
    """
    today = store_today(store)
    history = defaultdict(dict)
    imported = SupplyUsageRecord.objects.filter(store=store, ingredient_id__in=ingredient_ids, date__lt=today)
    for ingredient_id, day, quantity in imported.values_list("ingredient_id", "date", "quantity_used"):
        history[ingredient_id][day] = quantity
    # TODO(Sprint 2, sync): a store on another node is asked for these (or a peer holding its backup).
    own = (
        InventoryUsage.objects.filter(
            inventory__store=store,
            inventory__ingredient_id__in=ingredient_ids,
            reason__in=[InventoryUsage.ORDER, InventoryUsage.WASTE],
        )
        .annotate(day=TruncDate("created_at", tzinfo=ZoneInfo(store.time_zone)))
        .filter(day__lt=today)
        .values("inventory__ingredient_id", "day")
        .annotate(total=Sum("change_amount"))
        .order_by()
    )
    for row in own:
        history[row["inventory__ingredient_id"]][row["day"]] = -row["total"]
    return {ingredient_id: _fill_gaps(days) for ingredient_id, days in history.items() if days}


def run_supply_forecast(caller, store_ids=None, ingredient_ids=None, import_id=None) -> dict:
    """LLD RunSupplyForecast. Runs in the Celery worker (tasks.run_supply_forecast): every night on
    the supply hub, after each import, and when a logistics manager starts it from the dashboard.

    A series that can't be forecast is reported in the result instead of failing the run.
    """
    stores = _forecast_stores(caller, store_ids)
    ingredients = _ingredients(ingredient_ids)
    csv_import = None
    if import_id:
        csv_import = CsvImport.objects.filter(id=as_uuid(import_id), import_type=CsvImport.SUPPLY_USAGE).first()
        if csv_import is None:
            raise NotFound("That supply usage import was not found.", code="import_not_found")

    run_at = timezone.now()
    rows, skipped, accuracy = [], [], []
    for store in stores:
        if ingredients is not None:
            wanted = [i.id for i in ingredients]
        else:
            wanted = list(Inventory.objects.filter(store=store).values_list("ingredient_id", flat=True))
        history = usage_history(store, wanted)
        start = store_today(store)
        for ingredient_id in wanted:
            series = history.get(ingredient_id, {})
            if len(series) < baseline.MIN_HISTORY_DAYS:
                skipped.append({"storeId": store.id, "ingredientId": ingredient_id, "daysOfHistory": len(series)})
                continue
            check = baseline.accuracy(series)
            if baseline.much_worse_than_last_month(check):
                logger.warning(
                    "Forecast for store %s, item %s does worse than repeating last month: %s",
                    store.id,
                    ingredient_id,
                    check,
                )
            accuracy.append(
                {"storeId": store.id, "ingredientId": ingredient_id, "modelType": baseline.MODEL_TYPE, **check}
            )
            for p in baseline.fit_and_predict(series, start):
                row = SupplyForecast(
                    store=store,
                    ingredient_id=ingredient_id,
                    csv_import=csv_import,
                    date=p.date,
                    predicted_quantity=p.predicted,
                    lower_bound=p.lower,
                    upper_bound=p.upper,
                    model_type=baseline.MODEL_TYPE,
                    created_at=run_at,
                )
                row.stamp_sync_fields()  # bulk_create skips save()
                rows.append(row)
    with transaction.atomic():
        SupplyForecast.objects.bulk_create(rows, batch_size=BULK_BATCH_SIZE)
        record_changes(rows, CREATE)  # bulk_create skips save()
    return {"seriesForecast": len(accuracy), "skipped": skipped, "accuracy": accuracy, "createdAt": run_at}


# --- reading forecasts ---------------------------------------------------------------------------
def latest_forecasts(store_ids, ingredient_ids=None, *, start=None, end=None) -> tuple[dict, dict]:
    """The most recent run for each store and ingredient (every reader uses only that run).

    Returns ({(store id, ingredient id): [SupplyForecast by date]}, {(store id, ingredient id): run time}).
    """
    found = SupplyForecast.objects.filter(store_id__in=store_ids)
    if ingredient_ids is not None:
        found = found.filter(ingredient_id__in=ingredient_ids)
    latest = {
        (r["store_id"], r["ingredient_id"]): r["latest"]
        for r in found.values("store_id", "ingredient_id").annotate(latest=Max("created_at")).order_by()
    }
    if not latest:
        return {}, {}
    rows = found.filter(created_at__in=set(latest.values()))
    if start:
        rows = rows.filter(date__gte=start)
    if end:
        rows = rows.filter(date__lte=end)
    by_pair = defaultdict(list)
    for row in rows.order_by("date"):
        key = (row.store_id, row.ingredient_id)
        if latest[key] == row.created_at:
            by_pair[key].append(row)
    return by_pair, latest


def has_forecast(store) -> bool:
    return SupplyForecast.objects.filter(store=store).exists()


def _run_out_date(quantity, forecast_rows, today):
    """Subtract each day's predicted usage from the current quantity (LLD CheckInventory step 4)."""
    if quantity <= 0:
        return today
    left = quantity
    for row in forecast_rows:
        left -= row.predicted_quantity
        if left <= 0:
            return row.date
    return None


def predicted_run_out_dates(store, quantities: dict) -> dict:
    """{ingredient id: the day it's expected to run out, or None} for {ingredient id: quantity}.

    None when there is no forecast or the item lasts past the forecast's 30 days.
    """
    today = store_today(store)
    forecasts, _ = latest_forecasts([store.id], list(quantities), start=today)
    result = {}
    for ingredient_id, quantity in quantities.items():
        rows = forecasts.get((store.id, ingredient_id))
        result[ingredient_id] = _run_out_date(quantity, rows, today) if rows else None
    return result


# --- supply schedules ----------------------------------------------------------------------------
def add_months(day: date, months: int) -> date:
    """The same day `months` later, or the month's last day when it is shorter (Jan 31 -> Feb 28)."""
    month_index = day.month - 1 + months
    year, month = day.year + month_index // 12, month_index % 12 + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def delivery_dates(schedule, start: date, end: date) -> list:
    """The schedule's delivery days from `start` to `end`: its startDate, then one frequency apart."""
    if schedule.frequency == SupplySchedule.MONTHLY:
        found, n = [], 0
        while (day := add_months(schedule.start_date, n)) <= end:
            if day >= start:
                found.append(day)
            n += 1
        return found
    step = FREQUENCY_DAYS[schedule.frequency]
    first = schedule.start_date
    if first < start:
        first += timedelta(days=-(-(start - first).days // step) * step)  # the first delivery on or after start
    if first > end:
        return []
    return [first + timedelta(days=step * n) for n in range((end - first).days // step + 1)]


def schedule_to_dict(schedule) -> dict:
    return {
        "id": schedule.id,
        "storeId": schedule.store_id,
        "storeName": schedule.store.name,
        "supplyHubId": schedule.supply_hub_id,
        "supplyHubName": schedule.supply_hub.name,
        "ingredientId": schedule.ingredient_id,
        "ingredientName": schedule.ingredient.name,
        "unit": schedule.ingredient.unit,
        "quantity": schedule.quantity,
        "frequency": schedule.frequency,
        "startDate": schedule.start_date,
        "createdByUserId": schedule.created_by_id,
    }


def _suggested_quantities(forecast_rows) -> dict | None:
    """LLD GetSupplyForecast step 6: forecast usage (upperBound) over one period of each frequency."""
    if not forecast_rows:
        return None
    per_day = sum((r.upper_bound for r in forecast_rows), ZERO) / len(forecast_rows)
    return {f: (per_day * days).quantize(CENT, rounding=ROUND_UP) for f, days in FREQUENCY_DAYS.items()}


def suggested_quantity(store, ingredient_id, frequency):
    """The suggested delivery for one store, item, and frequency, from its latest forecast (or None)."""
    forecasts, _ = latest_forecasts([store.id], [ingredient_id], start=store_today(store))
    suggested = _suggested_quantities(forecasts.get((store.id, ingredient_id)))
    return suggested[frequency] if suggested else None


def _audit_values(values) -> dict | None:
    """Schedule values as JSON for the audit log (no personal data)."""
    if values is None:
        return None
    keys = ("storeId", "supplyHubId", "ingredientId", "quantity", "frequency", "startDate")
    return {k: str(values[k]) for k in keys}


@transaction.atomic
def save_supply_schedule(
    caller, *, store_id, ingredient_id, supply_hub_id, quantity, frequency, start_date=None, schedule_id=None
) -> dict:
    """LLD SaveSupplySchedule: create a schedule, or update the one `schedule_id` names."""
    store = get_active_store(store_id)
    if not _can_plan_for(caller, store):
        raise NotPermitted("Only the logistics managers for this store's region can plan its supplies.")
    ingredient = Ingredient.objects.filter(id=as_uuid(ingredient_id), is_active=True).first()
    if ingredient is None:
        raise NotFound("That supply item was not found.", code="ingredient_not_found")
    hub = SupplyHub.objects.filter(id=as_uuid(supply_hub_id), is_active=True).first()
    if hub is None:
        raise NotFound("That supply hub was not found.", code="hub_not_found")

    schedule = None
    if schedule_id:
        schedule = SupplySchedule.objects.select_for_update().filter(id=as_uuid(schedule_id)).first()
        if schedule is None:
            raise NotFound("That supply schedule was not found.", code="schedule_not_found")
        if (schedule.store_id, schedule.ingredient_id) != (store.id, ingredient.id):
            raise InvalidInput("That schedule is for a different store or supply item.", code="schedule_mismatch")

    distance = haversine_miles(hub.latitude, hub.longitude, store.latitude, store.longitude)
    if distance > MAX_HUB_DISTANCE_MILES:
        raise InvalidInput(
            f"{hub.name} is {distance:,.0f} miles from {store.name}. "
            f"A hub can only supply stores within {MAX_HUB_DISTANCE_MILES:,} miles.",
            code="hub_too_far",
        )
    if schedule is None and SupplySchedule.objects.filter(store=store, ingredient=ingredient).exists():
        raise Conflict(f"{store.name} already has a schedule for {ingredient.name}.", code="schedule_exists")
    quantity = as_quantity(quantity)
    if quantity <= 0:
        raise InvalidInput("The quantity must be greater than zero.", code="quantity_invalid")
    if frequency not in FREQUENCIES:
        raise InvalidInput("Frequency must be daily, weekly, biweekly, or monthly.", code="frequency_invalid")
    if start_date is not None:
        start_date = as_date(start_date)
        if start_date < store_today(store):
            raise InvalidInput("The first delivery can't be in the past.", code="date_in_past")

    before = schedule_to_dict(schedule) if schedule else None
    if schedule is None:
        schedule = SupplySchedule(store=store, ingredient=ingredient, start_date=start_date or store_today(store))
    elif start_date is not None:
        schedule.start_date = start_date
    schedule.supply_hub = hub
    schedule.quantity = quantity
    schedule.frequency = frequency
    schedule.created_by = caller
    schedule.save()
    after = schedule_to_dict(schedule)
    events.audit(
        caller,
        "supply schedule saved",
        schedule,
        details={"before": _audit_values(before), "after": _audit_values(after)},
    )

    result = {"schedule": after, "distanceMiles": Decimal(str(round(distance, 1))), "warning": None}
    suggested = suggested_quantity(store, ingredient.id, frequency)
    if suggested is not None and quantity < suggested:
        result["warning"] = (
            f"The forecast suggests {suggested} {ingredient.unit} per {PERIOD_NAMES[frequency]}; "
            f"this schedule sends {quantity}."
        )
    return result


def get_supply_schedules(caller, store_id=None, supply_hub_id=None, ingredient_ids=None) -> list:
    """LLD GetSupplySchedules: the caller's schedules, sorted by store, then by supply item."""
    stores = _viewable_stores(caller, store_id)
    found = SupplySchedule.objects.filter(store__in=stores).select_related("store", "supply_hub", "ingredient")
    if supply_hub_id:
        hub = SupplyHub.objects.filter(id=as_uuid(supply_hub_id)).first()
        if hub is None:
            raise NotFound("That supply hub was not found.", code="hub_not_found")
        found = found.filter(supply_hub=hub)
    ingredients = _ingredients(ingredient_ids)
    if ingredients is not None:
        found = found.filter(ingredient__in=ingredients)
    return [schedule_to_dict(s) for s in found.order_by("store__name", "ingredient__name")]


@transaction.atomic
def delete_supply_schedule(caller, schedule_id) -> bool:
    """LLD DeleteSupplySchedule. Shipments already created from the schedule are not changed."""
    schedule = (
        SupplySchedule.objects.select_for_update(of=("self",))
        .select_related("store", "supply_hub", "ingredient")
        .filter(id=as_uuid(schedule_id))
        .first()
    )
    if schedule is None or not _can_view(caller, schedule.store):
        raise NotFound("That supply schedule was not found.", code="schedule_not_found")
    if not _can_plan_for(caller, schedule.store):
        raise NotPermitted("Only the logistics managers for this store's region can remove its schedules.")
    events.audit(
        caller, "supply schedule deleted", schedule, details={"deleted": _audit_values(schedule_to_dict(schedule))}
    )
    delete_synced(schedule)
    return True


# --- GetSupplyForecast ---------------------------------------------------------------------------
def _group(rows, group_by) -> list:
    if group_by == "day":
        return [
            {
                "date": r.date,
                "predictedQuantity": r.predicted_quantity,
                "lowerBound": r.lower_bound,
                "upperBound": r.upper_bound,
            }
            for r in rows
        ]
    weeks = {}
    for r in rows:
        week = r.date - timedelta(days=r.date.weekday())  # the week's Monday
        totals = weeks.setdefault(
            week, {"date": week, "predictedQuantity": ZERO, "lowerBound": ZERO, "upperBound": ZERO}
        )
        totals["predictedQuantity"] += r.predicted_quantity
        totals["lowerBound"] += r.lower_bound
        totals["upperBound"] += r.upper_bound
    return list(weeks.values())


def get_supply_forecast(caller, store_id=None, ingredient_ids=None, start_date=None, end_date=None, group_by="day"):
    """LLD GetSupplyForecast: the latest forecast for each store and supply item, with the current
    stock, the supply schedule, the expected shortfall, and a suggested quantity for each frequency."""
    stores = _viewable_stores(caller, store_id)
    ingredients = _ingredients(ingredient_ids)
    if group_by not in ("day", "week"):
        raise InvalidInput("Group by day or week.", code="group_by_invalid")
    today = min((store_today(s) for s in stores), default=timezone.localdate())
    last_day = today + timedelta(days=baseline.HORIZON_DAYS - 1)
    start = as_date(start_date) if start_date else today
    end = as_date(end_date) if end_date else last_day
    if start < today or end > last_day or start > end:
        raise InvalidInput(
            f"Choose days from {today.isoformat()} to {last_day.isoformat()}.", code="dates_out_of_range"
        )

    store_ids = [s.id for s in stores]
    wanted = {i.id for i in ingredients} if ingredients is not None else None
    forecasts, run_times = latest_forecasts(store_ids, wanted, start=today)
    stock = Inventory.objects.filter(store__in=stores)
    if wanted is not None:
        stock = stock.filter(ingredient_id__in=wanted)
    quantities = {(inv.store_id, inv.ingredient_id): inv.quantity for inv in stock}
    schedules = {
        (s.store_id, s.ingredient_id): s
        for s in SupplySchedule.objects.filter(store__in=stores).select_related("store", "supply_hub", "ingredient")
    }
    pairs = set(quantities) | set(run_times)
    if wanted is not None:
        pairs = {p for p in pairs if p[1] in wanted} | {(s, i) for s in store_ids for i in wanted}
    names = {i.id: i for i in Ingredient.objects.filter(id__in={p[1] for p in pairs})}
    by_store = {s.id: s for s in stores}

    items = []
    for pair in pairs:
        store, ingredient = by_store[pair[0]], names[pair[1]]
        horizon = forecasts.get(pair, [])
        in_range = [r for r in horizon if start <= r.date <= end]
        quantity = quantities.get(pair, ZERO)
        schedule = schedules.get(pair)
        deliveries = len(delivery_dates(schedule, start, end)) * schedule.quantity if schedule else ZERO
        usage_high = sum((r.upper_bound for r in in_range), ZERO)
        items.append(
            {
                "storeId": store.id,
                "storeName": store.name,
                "ingredientId": ingredient.id,
                "name": ingredient.name,
                "unit": ingredient.unit,
                "periods": _group(in_range, group_by),
                "totalPredicted": sum((r.predicted_quantity for r in in_range), ZERO),
                "currentQuantity": quantity,
                "predictedRunOutDate": _run_out_date(quantity, horizon, store_today(store)) if horizon else None,
                "schedule": schedule_to_dict(schedule) if schedule else None,
                "scheduledDeliveries": deliveries,
                "expectedShortfall": max(usage_high - quantity - deliveries, ZERO) if in_range else None,
                "suggestedQuantities": _suggested_quantities(horizon),
                "modelType": horizon[0].model_type if horizon else None,
                "createdAt": run_times.get(pair),
                "note": (
                    None
                    if horizon
                    else (
                        f"No forecast yet. A forecast needs at least {baseline.MIN_HISTORY_DAYS} days "
                        "of usage history for this store and item."
                    )
                ),
            }
        )
    items.sort(key=lambda i: (i["storeName"], i["name"]))
    return {"startDate": start, "endDate": end, "groupBy": group_by, "items": items}


# --- the supply hub's nightly shipments ------------------------------------------------------------
def create_scheduled_shipments(for_date=None) -> list:
    """LLD CreateShipment, run by the supply hub node each night: one shipment per hub and store for
    the schedule deliveries due the next day (or `for_date`). A delivery is skipped if a shipment from
    that hub to that store on that date already has the item, so running it twice is safe.
    Returns the created shipments."""
    due = defaultdict(list)
    schedules = SupplySchedule.objects.filter(store__is_active=True, supply_hub__is_active=True).select_related(
        "store", "supply_hub"
    )
    # TODO(Sprint 2, sync): a hub node runs this only for its own hub's schedules.
    for schedule in schedules:
        day = as_date(for_date) if for_date else store_today(schedule.store) + timedelta(days=1)
        if delivery_dates(schedule, day, day):
            due[(schedule.supply_hub, schedule.store, day)].append(schedule)

    created = []
    for (hub, store, day), group in due.items():
        already = set(
            ShipmentItem.objects.filter(shipment__supply_hub=hub, shipment__store=store, shipment__scheduled_date=day)
            .exclude(shipment__status=Shipment.CANCELED)
            .values_list("ingredient_id", flat=True)
        )
        items = [(s.ingredient_id, s.quantity) for s in group if s.ingredient_id not in already]
        if not items:
            continue
        try:
            created.append(
                create_shipment(
                    None, store_id=store.id, scheduled_date=day, items=items, supply_hub_id=hub.id, scheduled=True
                )
            )
        except ServiceError:
            logger.exception("Could not create the scheduled shipment from %s to %s on %s", hub, store, day)
    return created
