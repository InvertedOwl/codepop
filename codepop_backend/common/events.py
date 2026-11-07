"""Hook points for cross-cutting side effects that later sprints implement.

Services call these at the moments the LLD says "sends the user a
Notification" or "writes an AuditLog entry". In Sprint 1 they only log, so the
call sites already exist and later work only fills in these functions.

    order_updated  -> body by Dev F (notifications.services.notify, Sprint 2)
    audit          -> body by Dev A (auditLog table, Sprint 2)

Staff alerts (low stock, machine warnings, complaints) call notifications.services.notify
directly with recipients from users.scope; there is no event for them here.
"""

import logging

logger = logging.getLogger("codepop.events")


def order_updated(order, message: str) -> None:
    """LLD: 'Sends the user an order update Notification'. TODO(Sprint 2): notification table + push."""
    logger.info("order %s: %s", order.id, message)


def audit(actor, action: str, target, details=None) -> None:
    """LLD auditLog. TODO(Sprint 2): append-only auditLog table."""
    logger.info("audit actor=%s action=%s target=%s details=%s", getattr(actor, "id", None), action, target, details)
