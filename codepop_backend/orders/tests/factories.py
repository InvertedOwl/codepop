"""Test data for the orders app. Shared factories (make_world, make_user) live in common/testing.py."""

from datetime import timedelta
from decimal import Decimal

from django.utils import timezone

from maintenance.tests.factories import make_machine
from orders.models import CoolerStatus, Order, OrderItem, Payment, PickupCooler


def make_working_machine(store):
    """A machine in normal status, so the store can fill orders (maintenance.services.store_can_fill_orders:
    the LLD says a store with no machines takes no orders)."""
    return make_machine(store)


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


def make_paid_order(store, drink, pickup_code="PAID12", quantity=1):
    """A `waiting_to_start` order, paid in full by card, ready to be started."""
    total = drink.base_price * quantity
    order = Order(
        store=store, status="waiting_to_start", start_method="start_button", pickup_code=pickup_code, total_price=total
    )
    order.save()
    OrderItem(order=order, drink=drink, quantity=quantity, unit_price=drink.base_price).save()
    Payment(
        order=order,
        amount=total,
        payment_method=Payment.CARD,
        payment_status=Payment.SUCCESSFUL,
        processor_payment_id=f"pi_test_{order.id.hex}",
    ).save()
    return order


def make_in_progress_order(store, pickup_code="PROG12"):
    now = timezone.now()
    order = Order(
        store=store,
        status="in_progress",
        start_method="start_button",
        pickup_code=pickup_code,
        total_price=Decimal("5.00"),
        created_at=now,
        started_at=now,
    )
    order.save()
    return order


def make_scheduled_order(store, drink, ready_at, *, status="scheduled", paid=True, pickup_code="SCHD12", user=None):
    """A `scheduled_time` order for `ready_at`, placed an hour ago; `paid` adds a successful card payment."""
    order = Order(
        store=store,
        user=user,
        created_at=timezone.now() - timedelta(hours=1),
        status=status,
        start_method="scheduled_time",
        scheduled_ready_time=ready_at,
        pickup_code=pickup_code,
        total_price=drink.base_price,
    )
    order.save()
    OrderItem(order=order, drink=drink, quantity=1, unit_price=drink.base_price).save()
    if paid:
        Payment(
            order=order,
            amount=drink.base_price,
            payment_method=Payment.CARD,
            payment_status=Payment.SUCCESSFUL,
            processor_payment_id=f"pi_test_{order.id.hex}",
        ).save()
    return order
