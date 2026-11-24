"""Background and scheduled jobs for the `common` app. Owned by the app's owner.

Write each job as a `@shared_task` that calls a function in `services.py` (the job holds no logic
of its own), and declare its schedule here. `common.scheduling` picks it up; nothing else to edit.

    from celery import shared_task

    @shared_task
    def example_job():
        services.example_job()

    PERIODIC_TASKS = {
        "common.example_job": {"task": "common.tasks.example_job", "schedule": 60},  # seconds or crontab
    }
"""

from celery import shared_task
from django.conf import settings


@shared_task(ignore_result=True)
def sync_push():
    """Send the outbox to peers and retry held changes (common/sync_engine.py)."""
    from . import sync_engine

    sync_engine.push_all()


PERIODIC_TASKS: dict = {
    # LLD Store-to-store sync: "Every second or two, the Celery worker sends the new rows".
    "common.sync_push": {
        "task": "common.tasks.sync_push",
        "schedule": settings.SYNC_INTERVAL_SECONDS,
        "options": {"expires": settings.SYNC_INTERVAL_SECONDS * 2},  # a late run is skipped, not stacked
    },
}
