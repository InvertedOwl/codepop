"""Background and scheduled jobs for the `orders` app. Each job only calls a service; its schedule is in
PERIODIC_TASKS, which `common.scheduling` collects."""

import logging

from celery import shared_task
from django.core.cache import cache
from django.core.exceptions import ObjectDoesNotExist
from django.dispatch import receiver
from django.utils.dateparse import parse_datetime

from common.errors import NotFound
from common.sync import node_reconnected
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


@shared_task
def rerun_revenue_after_sync(at, changed_at, order_id=None, payment_id=None):
    """LLD CalculateDailyRevenue again for a day whose payment or refund arrived late through sync
    (queued by orders/signals.py)."""
    store = _this_store()
    if store is None:
        return None
    row = services.rerun_revenue_after_sync(
        store.id, parse_datetime(at), parse_datetime(changed_at), order_id=order_id, payment_id=payment_id
    )
    return str(row["date"]) if row else None


@shared_task
def process_queued_payments():
    """LLD ProcessQueuedPayments, for this node's own store."""
    store = _this_store()
    if store is None:
        return None
    result = services.process_queued_payments(store.id)
    result["refundsFailing"] = [str(i) for i in result["refundsFailing"]]
    return result


@receiver(node_reconnected)
def _process_payments_on_reconnect(sender, **kwargs):
    """LLD ProcessQueuedPayments: also runs as soon as the node reconnects after being offline."""
    process_queued_payments.delay()


PERIODIC_TASKS = {
    "orders.expire_cooler_orders": {"task": "orders.tasks.expire_cooler_orders", "schedule": 60},
    "orders.advance_scheduled_orders": {"task": "orders.tasks.advance_scheduled_orders", "schedule": 60},
    "orders.close_out_revenue": {"task": "orders.tasks.close_out_revenue", "schedule": 30 * 60},
    "orders.process_queued_payments": {"task": "orders.tasks.process_queued_payments", "schedule": 5 * 60},
}
