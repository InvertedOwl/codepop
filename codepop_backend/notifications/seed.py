"""Seed data for the `notifications` app: a few unread alerts for the demo store's managers, so the manager
dashboard's Alerts panel has something to show. See common/seeding.py for the step order numbers and `ctx`.

Rows are saved directly rather than through notify(), so seeding never tries to queue a push."""

from catalog.models import Inventory
from common.seeding import get_or_save
from users.scope import managers_for

from .models import Notification, NotificationIngredient


def seed_alerts(ctx):
    """A low-stock alert and a complaint alert for each manager of the demo customer's home store."""
    store = ctx["users"]["customer"].home_store
    vanilla = ctx["ingredients"]["Vanilla"]
    inventory = Inventory.objects.filter(store=store, ingredient=vanilla).first()
    for manager in managers_for(store):
        low = get_or_save(
            Notification,
            {"user": manager, "store": store, "type": "low_stock"},
            inventory=inventory,
            message="Vanilla is running low: 4 pumps left (low-stock level 5).",
        )
        get_or_save(NotificationIngredient, {"notification": low, "ingredient": vanilla})
        get_or_save(
            Notification,
            {"user": manager, "store": store, "type": "other"},
            message="A customer left a complaint about a flat drink. See Complaints for details.",
        )


SEED_STEPS = [(90, seed_alerts)]
