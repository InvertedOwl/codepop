"""Background and scheduled jobs for the `forecasting` app. Each job only calls a service.

Forecast fitting always runs here, in the Celery worker, never inside an app request (LLD).
"""

from celery import shared_task
from celery.schedules import crontab

from . import services


@shared_task
def run_supply_forecast(store_ids=None, ingredient_ids=None, import_id=None):
    """LLD RunSupplyForecast, queued after an import or from the supply dashboard."""
    services.run_supply_forecast(None, store_ids, ingredient_ids, import_id)


@shared_task
def nightly_supply_forecast():
    """LLD RunSupplyForecast: "Run by the supply hub node every night for its region"."""
    services.run_supply_forecast(None)


@shared_task
def create_scheduled_shipments():
    """LLD CreateShipment: the supply hub node's nightly shipments for its SupplySchedules."""
    services.create_scheduled_shipments()


# Times are UTC (CELERY_TIMEZONE): overnight in every US time zone. Tomorrow's shipments are
# planned first, then the forecast runs, then catalog.tasks checks for shortages in the morning.
PERIODIC_TASKS = {
    "forecasting.create_scheduled_shipments": {
        "task": "forecasting.tasks.create_scheduled_shipments",
        "schedule": crontab(hour=8, minute=0),
    },
    "forecasting.nightly_supply_forecast": {
        "task": "forecasting.tasks.nightly_supply_forecast",
        "schedule": crontab(hour=9, minute=0),
    },
}
