"""Test data for the orders app. Shared factories (make_world, make_user) live in common/testing.py."""

from decimal import Decimal

from django.utils import timezone

from orders.models import CoolerStatus, Order, PickupCooler


def make_cooler(store, number=1, **kw):
    cooler = PickupCooler(store=store, cooler_number=number, **kw)
    cooler.save()
    return cooler


def make_ready_order(store, pickup_code="RDY123", **kw):
    """An order that has been made and is waiting to be put in a cooler."""
    now = timezone.now()
    fields = dict(
        store=store,
        status="ready",
        start_method="start_button",
        pickup_code=pickup_code,
        total_price=Decimal("5.00"),
        created_at=now,
        started_at=now,
        ready_at=now,
    )
    fields.update(kw)
    order = Order(**fields)
    order.save()
    return order


def place_in_cooler(order, cooler):
    """Set both sides of the order <-> cooler link, as the LLD says the application does."""
    cooler.status = CoolerStatus.IN_USE
    cooler.current_order = order
    cooler.occupied_since = timezone.now()
    cooler.save()
    order.cooler = cooler
    order.save()
