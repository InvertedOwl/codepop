from decimal import Decimal

from django.db import IntegrityError, connection, transaction
from django.test import TestCase
from django.utils import timezone

from common.testing import make_store, make_world
from orders.models import Order
from orders.tests.factories import make_cooler, make_ready_order, place_in_cooler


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


def _check_deferred_now():
    """The composite FKs are DEFERRABLE INITIALLY DEFERRED; check them now instead of at commit."""
    with connection.cursor() as cursor:
        cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")


class PickupCoolerConstraintTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.store = self.world.store

    def assertRejected(self, **kw):  # noqa: N802
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_cooler(self.store, **kw)

    def test_new_cooler_is_empty_and_active(self):
        cooler = make_cooler(self.store)
        self.assertEqual((cooler.status, cooler.is_active), ("empty", True))

    def test_cooler_number_must_be_positive(self):
        self.assertRejected(number=0)
        self.assertRejected(number=-1)

    def test_status_must_be_known(self):
        self.assertRejected(status="full")

    def test_in_use_iff_holding_an_order(self):
        order = make_ready_order(self.store)
        self.assertRejected(status="in_use")
        self.assertRejected(current_order=order, occupied_since=timezone.now())
        self.assertRejected(status="out_of_service", current_order=order, occupied_since=timezone.now())

    def test_occupied_since_iff_holding_an_order(self):
        order = make_ready_order(self.store)
        self.assertRejected(status="in_use", current_order=order)
        self.assertRejected(occupied_since=timezone.now())

    def test_cooler_numbers_are_unique_per_store(self):
        make_cooler(self.store, number=1)
        self.assertRejected(number=1)
        # Another store can have its own cooler 1.
        make_cooler(make_store("Logan North", self.store.region), number=1)

    def test_an_order_is_in_at_most_one_cooler(self):
        order = make_ready_order(self.store)
        make_cooler(self.store, 1, status="in_use", current_order=order, occupied_since=timezone.now())
        self.assertRejected(number=2, status="in_use", current_order=order, occupied_since=timezone.now())

    def test_order_and_cooler_reference_each_other(self):
        order = make_ready_order(self.store)
        cooler = make_cooler(self.store)
        place_in_cooler(order, cooler)
        _check_deferred_now()
        order.refresh_from_db()
        self.assertEqual((order.cooler, order.current_cooler), (cooler, cooler))

    def test_order_only_goes_in_a_cooler_once_ready(self):
        cooler = make_cooler(self.store)
        with self.assertRaises(IntegrityError), transaction.atomic():
            _order(self.store, cooler=cooler)

    def test_order_cannot_use_a_cooler_at_another_store(self):
        other_cooler = make_cooler(make_store("Logan North", self.store.region))
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_ready_order(self.store, cooler=other_cooler)
            _check_deferred_now()

    def test_cooler_cannot_hold_an_order_from_another_store(self):
        other_order = make_ready_order(make_store("Logan North", self.store.region))
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_cooler(self.store, status="in_use", current_order=other_order, occupied_since=timezone.now())
            _check_deferred_now()
