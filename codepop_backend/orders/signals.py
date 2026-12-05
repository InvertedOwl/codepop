"""Rows that arrive through sync and change a day's revenue (LLD CalculateDailyRevenue step 1).

A card payment or a completed refund applied from a peer (common.sync_engine.apply_change) may belong to a
day whose Revenue row is already saved. After the batch is committed, a task calculates that day again on
this store's node. Payments and refunds made on this node don't come through here.
"""

from django.db import transaction
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone

from common.outbox import is_applying_remote

from .models import Payment, Refund


def _rerun_after_commit(at, **target):
    def queue():
        from .tasks import rerun_revenue_after_sync

        rerun_revenue_after_sync.delay(at.isoformat(), timezone.now().isoformat(), **target)

    transaction.on_commit(queue)


@receiver(post_save, sender=Payment, dispatch_uid="orders.late_payment_revenue")
def _late_payment(sender, instance, **kwargs):
    if (
        is_applying_remote()
        and instance.payment_method == Payment.CARD
        and instance.payment_status == Payment.SUCCESSFUL
    ):
        _rerun_after_commit(instance.created_at, order_id=str(instance.order_id))


@receiver(post_save, sender=Refund, dispatch_uid="orders.late_refund_revenue")
def _late_refund(sender, instance, **kwargs):
    if is_applying_remote() and instance.status == Refund.COMPLETED and instance.completed_at:
        _rerun_after_commit(instance.completed_at, payment_id=str(instance.payment_id))
