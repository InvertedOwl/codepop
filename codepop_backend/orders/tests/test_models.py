from decimal import Decimal

from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from common.testing import make_world
from orders.models import Order


def _order(store, **kw):
    fields = dict(
        store=store,
        status="waiting_to_start",
        start_method="start_button",
        pickup_code="ABC123",
        total_price=Decimal("5.00"),
    )
    fields.update(kw)
    order = Order(**fields)
    order.save()
    return order


class OrderConstraintTests(TestCase):
    def setUp(self):
        self.world = make_world()

    def assertRejected(self, **kw):  # noqa: N802
        with self.assertRaises(IntegrityError), transaction.atomic():
            _order(self.world.store, **kw)

    def test_valid_order_saves(self):
        self.assertEqual(_order(self.world.store).status, "waiting_to_start")

    def test_scheduled_time_required_iff_scheduled(self):
        self.assertRejected(start_method="scheduled_time")
        self.assertRejected(scheduled_ready_time=timezone.now())

    def test_started_at_must_match_status(self):
        self.assertRejected(status="in_progress")
        self.assertRejected(started_at=timezone.now())

    def test_tax_cannot_exceed_total(self):
        self.assertRejected(tax_amount=Decimal("6.00"))

    def test_active_pickup_codes_are_unique_per_store(self):
        _order(self.world.store)
        self.assertRejected()
        # A finished order frees its code for reuse.
        Order.objects.update(status="canceled")
        _order(self.world.store)

    def test_remakes_are_free(self):
        original = _order(self.world.store)
        self.assertRejected(original_order=original, pickup_code="XYZ789")
