"""Notification service (contract owned by the notifications app, Dev F).

Phase 0 contract stubs: the signatures are final, the bodies only check their arguments and log.
Callers (Orders, Inventory, Maintenance, Accounts) use them now; Dev F fills in the bodies in
Sprint 2 without changing a call site. To change a signature, open a contract-only merge request.

    notify(recipients, type, message, ...)          -> list of created notifications
    recently_notified(user, type, since=..., ...)   -> bool  (SendMaintenanceAlerts repeat check)
    already_reported_ingredients(store, ids, since) -> set   (CheckForecastedShortages repeat check)

Who receives what is the caller's decision (LLD wording), using the helpers in `users.scope`:
managers_for(store), admins_for(store), repair_staff_for(store).
"""

import logging
from collections.abc import Iterable

logger = logging.getLogger("codepop.notifications")

# LLD notification.type
ORDER_UPDATE = "order_update"
PICKUP_REMINDER = "pickup_reminder"
LOW_STOCK = "low_stock"
MACHINE_WARNING = "machine_warning"
PROMOTIONAL = "promotional"
OTHER = "other"
TYPES = (ORDER_UPDATE, PICKUP_REMINDER, LOW_STOCK, MACHINE_WARNING, PROMOTIONAL, OTHER)

# LLD notification.alertKind (only for machine_warning)
WARNING_EXPIRING = "warning_expiring"
SERVICE_UPCOMING = "service_upcoming"
SERVICE_OVERDUE = "service_overdue"
ALERT_KINDS = (WARNING_EXPIRING, SERVICE_UPCOMING, SERVICE_OVERDUE)


def _check(type, alert_kind):
    if type not in TYPES:
        raise ValueError(f"Unknown notification type {type!r}.")
    if alert_kind is not None and (type != MACHINE_WARNING or alert_kind not in ALERT_KINDS):
        raise ValueError("alert_kind is only for machine_warning notifications, and must be an LLD alertKind.")


def notify(
    recipients: Iterable,
    type: str,
    message: str,
    *,
    store=None,
    order=None,
    inventory=None,
    machine=None,
    ingredients: Iterable = (),
    alert_kind: str | None = None,
    qr_code=None,
) -> list:
    """Create one Notification per recipient and push it to their devices (LLD "sends a Notification").

    recipients: Users. May be empty only when `order` is given (a guest's order notification,
                found later by order id: LLD CHECK userId IS NOT NULL OR orderId IS NOT NULL).
    ingredients: for low_stock, the ingredients reported (notificationIngredient rows).
    Returns the created notifications. Push is sent by the Celery worker, never inline.
    """
    _check(type, alert_kind)
    recipients = list(recipients)
    if not message:
        raise ValueError("A notification needs a message.")
    if not recipients and order is None:
        raise ValueError("A notification needs a recipient or an order.")
    # TODO(Sprint 2, Dev F): notification + notificationIngredient rows, then queue the push.
    logger.info(
        "notify type=%s kind=%s to=%s store=%s order=%s machine=%s ingredients=%s: %s",
        type,
        alert_kind,
        [getattr(u, "id", None) for u in recipients],
        getattr(store, "id", None),
        getattr(order, "id", None),
        getattr(machine, "id", None),
        [getattr(i, "id", i) for i in ingredients],
        message,
    )
    return []


def recently_notified(
    user,
    type: str,
    *,
    since,
    store=None,
    order=None,
    inventory=None,
    machine=None,
    alert_kind: str | None = None,
    unread_only: bool = False,
) -> bool:
    """True if `user` already has a matching notification created at or after `since`.

    SendMaintenanceAlerts: recently_notified(user, MACHINE_WARNING, machine=m, alert_kind=k,
    since=<epoch>, unread_only=True) skips a repeat of the same kind for the same machine.
    """
    _check(type, alert_kind)
    return False  # TODO(Sprint 2, Dev F): query the notification table


def already_reported_ingredients(store, ingredient_ids: Iterable, *, since) -> set:
    """Ingredient ids from `ingredient_ids` already sent in a low_stock notification for `store`
    at or after `since` (CheckForecastedShortages: "not reported again within 24 hours")."""
    return set()  # TODO(Sprint 2, Dev F): query notification + notificationIngredient
