"""Background and scheduled jobs for the `maintenance` app. Each job only calls a service; its schedule is
in PERIODIC_TASKS, which `common.scheduling` collects."""

import logging

from celery import shared_task
from django.core.cache import cache
from django.core.exceptions import ObjectDoesNotExist

from common.errors import NotFound
from users.services import this_node_store

from . import services

logger = logging.getLogger("codepop.maintenance")


def _this_store():
    """This node's store, or None when the jobs have nothing to do here (a supply hub, or an unseeded node)."""
    try:
        return this_node_store()
    except NotFound:
        return None
    except ObjectDoesNotExist:
        if cache.add("maintenance:warned-missing-node", True, timeout=3600):
            logger.warning("Machine jobs skipped: this node (settings.NODE_ID) is not in the database. Seed it first.")
        return None


@shared_task
def enforce_status_shutdowns(machine_id=None):
    """LLD EnforceStatusShutdowns: one machine at its deadline, or the sweep of this node's store."""
    if machine_id is not None:
        try:
            shut_down = services.enforce_status_shutdowns(machine_id=machine_id)
        except NotFound:
            return []
    else:
        store = _this_store()
        if store is None:
            return None
        shut_down = services.enforce_status_shutdowns(store_id=store.id)
    return [str(i) for i in shut_down]  # JSON-safe for the result backend


@shared_task
def send_maintenance_alerts():
    """LLD SendMaintenanceAlerts, once an hour for this node's own machines."""
    store = _this_store()
    if store is None:
        return None
    return services.send_maintenance_alerts(store_id=store.id)


PERIODIC_TASKS = {
    "maintenance.enforce_status_shutdowns": {"task": "maintenance.tasks.enforce_status_shutdowns", "schedule": 60},
    "maintenance.send_maintenance_alerts": {"task": "maintenance.tasks.send_maintenance_alerts", "schedule": 60 * 60},
}
