"""Seed data for the forecasting app (step 60): usage history, a forecast, and supply schedules.

Three Region C stores get 90 days of usage history (busier on weekends, with some day-to-day noise
that is the same every run), and the baseline forecast runs for them. CodePop Logan Main uses
Strawberry fast enough to run out within two days, so the shortage check has something to report.
"""

import random
from datetime import timedelta
from decimal import Decimal

from catalog.services import store_today
from common.models import CsvImport
from common.seeding import get_or_save

from .models import SupplySchedule, SupplyUsageRecord
from .services import run_supply_forecast

FORECAST_STORES = ["CodePop Logan Main", "CodePop North Logan", "CodePop Smithfield"]
HISTORY_DAYS = 90
DAILY_USAGE = {"soda": 300, "syrup": 25, "cream": 15, "add_in": 10}  # in each category's unit
BUSY = {("CodePop Logan Main", "Strawberry"): 260}  # about 2 days of its 500-pump stock
WEEKEND = 1.4  # Friday to Sunday
# (store, ingredient, quantity, frequency) from the region's hub
SCHEDULES = [
    ("CodePop Logan Main", "Coke", 2100, "weekly"),
    ("CodePop Logan Main", "Vanilla", 150, "weekly"),  # well under the forecast: the dashboard warns
    ("CodePop Logan Main", "Cream", 450, "monthly"),
    ("CodePop North Logan", "Sprite", 4000, "biweekly"),
]


def _usage(store, ingredient, day) -> Decimal:
    base = BUSY.get((store.name, ingredient.name), DAILY_USAGE[ingredient.category])
    noise = random.Random(f"{store.name}|{ingredient.name}|{day.isoformat()}").uniform(0.8, 1.2)
    weekend = WEEKEND if day.weekday() >= 4 else 1.0
    return Decimal(str(round(base * weekend * noise, 2)))


def seed_usage_history(ctx):
    stores = [ctx["stores"][name] for name in FORECAST_STORES if name in ctx["stores"]]
    if not stores or SupplyUsageRecord.objects.filter(store__in=stores).exists():
        return  # already seeded
    csv_import = CsvImport(
        import_type=CsvImport.SUPPLY_USAGE, file_name="seed-usage-history.csv", status=CsvImport.SUCCEEDED
    )
    csv_import.save()
    records = []
    for store in stores:
        today = store_today(store)
        for ingredient in ctx["ingredients"].values():
            for n in range(1, HISTORY_DAYS + 1):
                day = today - timedelta(days=n)
                record = SupplyUsageRecord(
                    csv_import=csv_import,
                    store=store,
                    ingredient=ingredient,
                    date=day,
                    quantity_used=_usage(store, ingredient, day),
                )
                record.id = SupplyUsageRecord.deterministic_id_for(store.id, ingredient.id, day)
                record.stamp_sync_fields()
                records.append(record)
    SupplyUsageRecord.objects.bulk_create(records, batch_size=2000)
    run_supply_forecast(None, [s.id for s in stores], import_id=csv_import.id)


def seed_schedules(ctx):
    hub = ctx["hubs"]["C"]
    for store_name, ingredient_name, quantity, frequency in SCHEDULES:
        store = ctx["stores"][store_name]
        get_or_save(
            SupplySchedule,
            {"store": store, "ingredient": ctx["ingredients"][ingredient_name]},
            supply_hub=hub,
            quantity=Decimal(quantity),
            frequency=frequency,
            start_date=store_today(store) + timedelta(days=2),
            created_by=ctx["users"]["logistics.c"],
        )


SEED_STEPS = [(60, seed_usage_history), (61, seed_schedules)]
