"""Test data for the ai_recommendation app (common/testing.py is frozen)."""

from datetime import timedelta

from django.utils import timezone

from common.testing import make_user
from orders import services as orders_services
from users import roles
from users.models import Preference, StaffAssignment


def make_staff(store, username="manny", role=roles.MANAGER, **extra):
    """A staff user. Managers and admins are assigned to `store`."""
    user = make_user(store, username, role=role, **extra)
    if role in roles.STORE_SCOPED_ROLES:
        StaffAssignment(user=user, store=store).save()
    return user


def like(user, *ingredients, kind=Preference.LIKE):
    for ingredient in ingredients:
        Preference(user=user, ingredient=ingredient, preference_type=kind).save()


def make_counted_order(user, store, *drinks, started_at=None, quantity=1):
    """An order that started being made at `started_at` (default: now), so it is a "counted order"."""
    started_at = started_at or timezone.now()
    order = orders_services.create_order(
        user,
        store_id=store.id,
        items=[(drink.id, quantity) for drink in drinks],
        start_method="start_button",
        now=started_at - timedelta(minutes=5),
    )
    order.status = "in_progress"
    order.started_at = started_at
    order.save()
    return order
