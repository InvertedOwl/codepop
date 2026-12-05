"""CalculateDailyRevenue step 1: a day is calculated again when a card payment or completed refund from that
day arrives late through sync (orders/signals.py -> tasks.rerun_revenue_after_sync)."""

from datetime import timedelta
from decimal import Decimal

from django.utils import timezone

from common import sync_engine
from common.tests.test_sync_engine import SyncTestCase
from orders import services
from orders.models import Order, Payment, Refund, Revenue

from .test_revenue import paid_order


def new_order(store, code, created_at):
    order = Order(
        store=store,
        status="canceled",
        start_method="start_button",
        pickup_code=code,
        total_price=Decimal("11.00"),
        tax_amount=Decimal("1.00"),
        created_at=created_at,
    )
    order.save()
    return order


def card_payment(order, at, code, status=Payment.SUCCESSFUL, method=Payment.CARD):
    """An unsaved payment, as a peer would send it."""
    return Payment(
        order=order,
        amount=Decimal("11.00"),
        payment_method=method,
        payment_status=status,
        processor_payment_id=f"pi_{code}" if method == Payment.CARD else None,
        created_at=at,
    )


class LateRevenueTests(SyncTestCase):
    def setUp(self):
        super().setUp()
        self.store = self.world.store
        self.now = timezone.now()
        self.yesterday_at = self.now - timedelta(days=1)
        self.yesterday = services._local_date(self.store, self.yesterday_at)
        self.today = services._local_date(self.store, self.now)

    def receive(self, *objs):
        """Apply rows from the Ogden node, and run what waits for the commit (the rerun task)."""
        with self.captureOnCommitCallbacks(execute=True):
            result = sync_engine.receive_batch(self.ogden.id, [self.ogden.change(o) for o in objs])
        self.assertEqual(result.counts["applied"], len(objs))

    def saved_day(self, day=None):
        services.calculate_daily_revenue(self.store.id, day or self.yesterday)
        return Revenue.objects.get(store=self.store, date=day or self.yesterday)

    def test_a_late_card_payment_recalculates_its_day(self):
        before = self.saved_day()
        self.assertEqual(before.gross_amount, Decimal("0"))
        order = new_order(self.store, "LATE01", self.yesterday_at)
        self.receive(card_payment(order, self.yesterday_at, "LATE01"))
        self.assertEqual(Revenue.objects.get(id=before.id).gross_amount, Decimal("10.00"))  # pre-tax share

    def test_a_late_completed_refund_recalculates_the_day_it_completed(self):
        payment = paid_order(self.store, self.yesterday_at - timedelta(days=1), code="REF001")
        row = self.saved_day()
        refund = Refund(
            payment=payment, amount=Decimal("5.50"), status=Refund.COMPLETED, completed_at=self.yesterday_at
        )
        self.receive(refund)
        self.assertEqual(Revenue.objects.get(id=row.id).refund_amount, Decimal("5.00"))

    def test_a_past_day_without_a_row_gets_one(self):
        two_days_ago = self.yesterday_at - timedelta(days=1)
        order = new_order(self.store, "OLD001", two_days_ago)
        self.receive(card_payment(order, two_days_ago, "OLD001"))
        day = services._local_date(self.store, two_days_ago)
        self.assertEqual(Revenue.objects.get(store=self.store, date=day).gross_amount, Decimal("10.00"))

    def test_today_without_a_row_waits_for_the_nightly_close_out(self):
        order = new_order(self.store, "NOW001", self.now)
        self.receive(card_payment(order, self.now, "NOW001"))
        self.assertFalse(Revenue.objects.filter(store=self.store, date=self.today).exists())

    def test_payments_that_are_not_money_received_are_ignored(self):
        row = self.saved_day()
        order = new_order(self.store, "PEND01", self.yesterday_at)
        self.receive(
            card_payment(order, self.yesterday_at, "PEND01", status=Payment.PENDING),
            card_payment(order, self.yesterday_at, "PTS001", method=Payment.LOYALTY_POINTS),
        )
        self.assertEqual(Revenue.objects.get(id=row.id).created_at, row.created_at)  # not recalculated

    def test_another_stores_payment_is_left_to_its_own_node(self):
        order = new_order(self.ogden.store, "OGD001", self.yesterday_at)  # this node holds a backup copy
        self.receive(card_payment(order, self.yesterday_at, "OGD001"))
        self.assertFalse(Revenue.objects.filter(store=self.ogden.store).exists())

    def test_local_payments_dont_trigger_a_rerun(self):
        row = self.saved_day()
        with self.captureOnCommitCallbacks(execute=True):
            paid_order(self.store, self.yesterday_at, code="LOCAL1")
        self.assertEqual(Revenue.objects.get(id=row.id).gross_amount, Decimal("0"))

    def test_a_row_calculated_after_the_change_is_not_redone(self):
        order = new_order(self.store, "DUP001", self.yesterday_at)
        changed_at = timezone.now()
        card_payment(order, self.yesterday_at, "DUP001").save()
        self.saved_day()  # e.g. an earlier task from the same batch
        self.assertIsNone(
            services.rerun_revenue_after_sync(self.store.id, self.yesterday_at, changed_at, order_id=order.id)
        )
        later = timezone.now() + timedelta(seconds=1)
        self.assertIsNotNone(
            services.rerun_revenue_after_sync(self.store.id, self.yesterday_at, later, order_id=order.id)
        )
