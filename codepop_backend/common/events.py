"""Hook points for cross-cutting side effects that later sprints implement.

Services call these at the moments the LLD says "sends the user a
Notification" or "writes an AuditLog entry". In Sprint 1 they only log, so the
call sites already exist and later work only fills in these functions.

    order_updated  -> an order_update Notification for the order's customer (body by Dev F)
    audit          -> writes the auditLog table (Dev A, Sprint 2 week 1)

Staff alerts (low stock, machine warnings, complaints) call notifications.services.notify
directly with recipients from users.scope; there is no event for them here.
"""

import logging

logger = logging.getLogger("codepop.events")


def order_updated(order, message: str) -> None:
    """LLD: 'Sends the user an order update Notification'.

    An account user's order notifies the user (and pushes to their devices). A guest's order gets a
    notification with no user, which the guest reads with GetOrderNotifications(OrderID, PickupCode).
    """
    from notifications import services as notifications  # notifications imports models that import common

    logger.info("order %s: %s", order.id, message)
    recipients = [order.user] if order.user_id else []
    notifications.notify(recipients, notifications.ORDER_UPDATE, message, store=order.store, order=order)


# Keys whose values are personal data. events.audit() logs them by name only (LLD auditLog notes).
PERSONAL_KEYS = {"name", "email", "email_hash", "password", "phone", "address", "latitude", "longitude"}
REDACTED = "(changed)"


def _scrub(details):
    if isinstance(details, dict):
        return {k: (REDACTED if k in PERSONAL_KEYS else _scrub(v)) for k, v in details.items()}
    if isinstance(details, list):
        return [_scrub(v) for v in details]
    return details


def audit(actor, action: str, target, details=None, *, entity_type=None, store=None):
    """LLD 'writes an AuditLog entry'. Returns the AuditLog row.

    actor        the User who did it, or None for the system (store system, scheduled job)
    action       short verb phrase, e.g. "cancel_order", "create_staff_account"
    target       the model instance acted on (preferred), or its id
    details      JSON-safe dict; personal fields (PERSONAL_KEYS) are kept by name, never by value
    entity_type  the LLD table name; only needed when `target` is a bare id
    store        the store the action belongs to; defaults to target.store when there is one
    """
    import json

    from django.core.serializers.json import DjangoJSONEncoder

    from .models import AuditLog

    is_row = hasattr(target, "_meta")
    entity_id = target.pk if is_row else target
    entity_type = entity_type or (target._meta.db_table if is_row else "unspecified")
    if store is None and is_row:
        store = getattr(target, "store", None)
    clean = json.loads(json.dumps(_scrub(details), cls=DjangoJSONEncoder)) if details is not None else None
    row = AuditLog(
        user=actor if getattr(actor, "pk", None) else None,
        store=store,
        action=action[:64],
        entity_type=entity_type[:64],
        entity_id=entity_id,
        details=clean,
    )
    row.save()
    logger.info("audit %s %s %s by %s", action, entity_type, entity_id, getattr(actor, "pk", None))
    return row
