"""Background and scheduled jobs for the `catalog` app. Each job only calls a service."""

from celery import shared_task
from celery.schedules import crontab

from . import services


@shared_task
def check_forecasted_shortages():
    """LLD CheckForecastedShortages: "Run once a day by the store node for each of its stores"."""
    services.check_all_forecasted_shortages()


# Times are UTC (CELERY_TIMEZONE). 13:00 UTC is early morning in every US time zone, after the
# supply hubs' nightly forecast (forecasting.tasks), so managers see warnings when they start the day.
PERIODIC_TASKS = {
    "catalog.check_forecasted_shortages": {
        "task": "catalog.tasks.check_forecasted_shortages",
        "schedule": crontab(hour=13, minute=0),
    },
}
