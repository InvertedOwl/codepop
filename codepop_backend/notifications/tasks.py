"""Background jobs for the `notifications` app. Each job only calls a service (common.scheduling collects
PERIODIC_TASKS; this app has no scheduled jobs)."""

from celery import shared_task

from . import services


@shared_task
def send_push(notification_ids):
    """LLD Push delivery: queued by notify() after its transaction commits."""
    return services.send_push(notification_ids)


PERIODIC_TASKS: dict = {}
