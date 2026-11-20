"""Background and scheduled jobs for the `orders` app. Each job only calls a service; its schedule is in
PERIODIC_TASKS, which `common.scheduling` collects."""

import logging

from celery import shared_task
from django.core.cache import cache
from django.core.exceptions import ObjectDoesNotExist

from common.errors import NotFound
from users.services import this_node_store

from . import services

logger = logging.getLogger("codepop.orders")


def _this_store():
    """This node's store, or None when the jobs have nothing to do here.

    A supply hub has no store, so the store jobs skip quietly. A node that isn't in the database yet
    (e.g. before `reset_db --seed`) is a setup problem: warn once an hour instead of failing every minute.
    """
    try:
        return this_node_store()
    except NotFound:
        return None
    except ObjectDoesNotExist:
        if cache.add("orders:warned-missing-node", True, timeout=3600):
            logger.warning("Order jobs skipped: this node (settings.NODE_ID) is not in the database. Seed it first.")
        return None


@shared_task
def expire_cooler_orders():
    """LLD ExpireCoolerOrders, for this node's own store."""
    store = _this_store()
    if store is None:
        return None
    result = services.expire_cooler_orders(store.id)
    return {key: [str(i) for i in ids] for key, ids in result.items()}  # JSON-safe for the result backend


@shared_task
def advance_scheduled_orders():
    """LLD AdvanceScheduledOrders, for this node's own store."""
    store = _this_store()
    if store is None:
        return None
    result = services.advance_scheduled_orders(store.id)
    return {key: [str(i) for i in ids] for key, ids in result.items()}


@shared_task
def close_out_revenue():
    """LLD CalculateDailyRevenue, nightly once this node's store has closed for the day."""
    store = _this_store()
    if store is None:
        return None
    return [str(row["date"]) for row in services.close_out_revenue(store.id)]


PERIODIC_TASKS = {
    "orders.expire_cooler_orders": {"task": "orders.tasks.expire_cooler_orders", "schedule": 60},
    "orders.advance_scheduled_orders": {"task": "orders.tasks.advance_scheduled_orders", "schedule": 60},
    "orders.close_out_revenue": {"task": "orders.tasks.close_out_revenue", "schedule": 30 * 60},
}
