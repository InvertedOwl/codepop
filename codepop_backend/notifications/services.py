"""Notification service (LLD > User Management Module: notification functions; ADR 005). Owned by Dev F.

Contract for other apps (signatures are final; change them only in a contract merge request):

    notify(recipients, type, message, ...)          -> list of created notifications
    recently_notified(user, type, since=..., ...)   -> bool  (SendMaintenanceAlerts repeat check)
    already_reported_ingredients(store, ids, since) -> set   (CheckForecastedShortages repeat check)

Who receives what is the caller's decision (LLD wording), using the helpers in `users.scope`:
managers_for(store), admins_for(store), repair_staff_for(store). An order update for the customer goes
through common.events.order_updated(), which calls notify().

LLD functions for the app: get_notifications, get_order_notifications, mark_notification_read,
register_push_device, remove_push_device. Push delivery (send_push) runs in the Celery worker.
"""

import logging
import secrets
from collections.abc import Iterable

from django.db import transaction
from django.utils import timezone

from common.errors import InvalidInput, NotFound, NotPermitted
from common.providers.push import get_push_provider

from .models import MAX_DEVICE_TOKEN_LENGTH, PLATFORMS, Notification, NotificationIngredient, PushDevice
from .queue import job_queue_reachable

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

# The push notification's title for each type; the body is the notification's message.
PUSH_TITLES = {
    ORDER_UPDATE: "Order update",
    PICKUP_REMINDER: "Pickup reminder",
    LOW_STOCK: "Low stock",
    MACHINE_WARNING: "Machine alert",
    PROMOTIONAL: "CodePop",
    OTHER: "CodePop",
}

DEFAULT_LIMIT = 50
MAX_LIMIT = 200


def _check(type, alert_kind):
    if type not in TYPES:
        raise ValueError(f"Unknown notification type {type!r}.")
    if alert_kind is not None and (type != MACHINE_WARNING or alert_kind not in ALERT_KINDS):
        raise ValueError("alert_kind is only for machine_warning notifications, and must be an LLD alertKind.")


# ---------------------------------------------------------------------------
# Contract for other slices
# ---------------------------------------------------------------------------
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

    recipients: Users. May be empty only when `order` is given: that is a guest's order notification,
                with no user, found later by order id (GetOrderNotifications).
    ingredients: for low_stock, the ingredients reported (notificationIngredient rows).
    store: defaults to the store of `order`, `inventory`, or `machine`, so GetNotifications can filter by store.
    Returns the created notifications. The push is queued for the Celery worker after the transaction
    commits, so a slow push never delays the request and a failed push never loses the notification.
    """
    _check(type, alert_kind)
    recipients = list(recipients)
    if not message:
        raise ValueError("A notification needs a message.")
    if not recipients and order is None:
        raise ValueError("A notification needs a recipient or an order.")
    if qr_code is not None and len(recipients) > 1:
        raise ValueError("A QR code is sent in at most one notification.")
    if store is None:
        store = next((getattr(obj, "store", None) for obj in (order, inventory, machine) if obj is not None), None)
    ingredient_ids = list(dict.fromkeys(getattr(i, "id", i) for i in ingredients))

    created = []
    with transaction.atomic():
        for user in recipients or [None]:
            notification = Notification(
                user=user,
                store=store,
                order=order,
                inventory=inventory,
                machine=machine,
                qr_code=qr_code,
                message=message,
                type=type,
                alert_kind=alert_kind,
            )
            notification.save()
            for ingredient_id in ingredient_ids:
                NotificationIngredient(notification=notification, ingredient_id=ingredient_id).save()
            created.append(notification)
        to_push = [n.id for n in created if n.user_id is not None]
        if to_push:
            transaction.on_commit(lambda: _queue_push(to_push))
    return created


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

    `user` None means a guest's order notification (no user). Each of store, order, inventory, machine
    and alert_kind narrows the match when given. SendMaintenanceAlerts: recently_notified(user,
    MACHINE_WARNING, machine=m, alert_kind=k, since=<epoch>, unread_only=True) skips a repeat of the same
    kind for the same machine.
    """
    _check(type, alert_kind)
    rows = Notification.objects.filter(user=user, type=type, created_at__gte=since)
    for field, value in (("store", store), ("order", order), ("inventory", inventory), ("machine", machine)):
        if value is not None:
            rows = rows.filter(**{field: value})
    if alert_kind is not None:
        rows = rows.filter(alert_kind=alert_kind)
    if unread_only:
        rows = rows.filter(is_read=False)
    return rows.exists()


def already_reported_ingredients(store, ingredient_ids: Iterable, *, since) -> set:
    """Ingredient ids from `ingredient_ids` already sent in a low_stock notification for `store`
    at or after `since` (CheckForecastedShortages: "not reported again within 24 hours").

    Counts both notificationIngredient rows and single-ingredient alerts that only set inventoryId (LLD)."""
    wanted = {getattr(i, "id", i) for i in ingredient_ids}
    if not wanted:
        return set()
    recent = Notification.objects.filter(store=store, type=LOW_STOCK, created_at__gte=since)
    listed = NotificationIngredient.objects.filter(notification__in=recent, ingredient_id__in=wanted).values_list(
        "ingredient_id", flat=True
    )
    single = recent.filter(inventory__ingredient_id__in=wanted).values_list("inventory__ingredient_id", flat=True)
    return set(listed) | set(single)


# ---------------------------------------------------------------------------
# Push delivery (LLD "Push delivery", after RemovePushDevice)
# ---------------------------------------------------------------------------
def _queue_push(notification_ids) -> bool:
    """Queue tasks.send_push. False (and logged) if the job queue is down: the notification stays in the app."""
    from . import tasks  # tasks imports this module

    if not job_queue_reachable():  # don't stall the request ~4 s on a refused connection
        logger.warning("Job queue down: push skipped for %d notification(s).", len(notification_ids))
        return False
    try:
        tasks.send_push.delay([str(i) for i in notification_ids])
    except Exception as exc:  # noqa: BLE001 - a queue outage must not fail the request that notified
        logger.warning("Could not queue push for %d notification(s): %s", len(notification_ids), exc)
        return False
    return True


def send_push(notification_ids) -> int:
    """Send each notification to its user's devices while the user has notificationsOptIn on.

    A token the push service reports as invalid is deleted, as in RemovePushDevice(). A provider error is
    logged and skipped, never raised: the notification is already saved and shows in the app.
    Returns the number of pushes sent.
    """
    rows = Notification.objects.filter(
        id__in=notification_ids, user__isnull=False, user__notifications_opt_in=True
    ).select_related("user")
    provider = get_push_provider()
    sent = 0
    for notification in rows:
        devices = {d.device_token: d for d in PushDevice.objects.filter(user_id=notification.user_id)}
        if not devices:
            continue
        data = {"notificationId": str(notification.id), "type": notification.type}
        if notification.order_id:
            data["orderId"] = str(notification.order_id)
        try:
            result = provider.send(list(devices), PUSH_TITLES[notification.type], notification.message, data)
        except Exception as exc:  # noqa: BLE001 - see docstring
            logger.warning("Push for notification %s failed: %s", notification.id, exc)
            continue
        sent += result.sent
        for token in result.invalid_tokens:
            device = devices.get(token)
            if device is not None:
                device.delete()  # synced delete: tombstone + outbox, so no node sends to it again
    return sent


# ---------------------------------------------------------------------------
# User service: notifications (LLD GetNotifications, GetOrderNotifications, MarkNotificationRead)
# ---------------------------------------------------------------------------
def notification_to_dict(notification):
    return {
        "id": notification.id,
        "type": notification.type,
        "message": notification.message,
        "storeId": notification.store_id,
        "orderId": notification.order_id,
        "inventoryId": notification.inventory_id,
        "machineId": notification.machine_id,
        "qrCodeId": notification.qr_code_id,
        "isRead": notification.is_read,
        "createdAt": notification.created_at,
    }


def _require_signed_in(caller):
    if caller is None:
        raise NotPermitted("Please sign in.", code="sign_in_required")


def get_notifications(caller, *, unread_only=False, types=None, store_id=None, before=None, limit=DEFAULT_LIMIT):
    """LLD GetNotifications: the caller's own notifications, newest first, with their unread count.

    TODO(Sprint 2): ask each of the caller's known stores through common.sync.known_store_fan_out once
    it reaches other nodes (Dev A). Until then this node's rows are listed and no store is unreachable.
    """
    _require_signed_in(caller)
    types = list(types or [])
    for t in types:
        if t not in TYPES:
            raise InvalidInput(f"{t!r} is not a notification type.", code="type_invalid")
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= MAX_LIMIT:
        raise InvalidInput(f"Limit must be from 1 to {MAX_LIMIT}.", code="limit_invalid")

    rows = Notification.objects.filter(user=caller)
    if unread_only:
        rows = rows.filter(is_read=False)
    if types:
        rows = rows.filter(type__in=types)
    if store_id is not None:
        rows = rows.filter(store_id=store_id)
    if before is not None:
        rows = rows.filter(created_at__lt=before)
    page = rows.order_by("-created_at", "-version")[:limit]
    return {
        "notifications": [notification_to_dict(n) for n in page],
        "unreadCount": Notification.objects.filter(user=caller, is_read=False).count(),
        "unreachableStoreIds": [],
    }


def get_order_notifications(order_id, pickup_code, *, mark_read=True):
    """LLD GetOrderNotifications: a guest order's notifications, for anyone with its pickup code.

    Only notifications with no user are returned; ones sent to a user or to staff about the same order
    never are. Each one's `isRead` is as it was before this call, so the app can tell which are new.
    The view limits how often it is called (LLD: at most once every 15 seconds).
    """
    from orders.models import Order  # read only: checks the pickup code, as GetOrderInfo does

    order = Order.objects.filter(id=order_id).only("id", "pickup_code").first()
    code = (pickup_code or "").strip().upper()
    if order is None or not code or not secrets.compare_digest(code, order.pickup_code):
        raise NotFound("Order not found. Check the order number and pickup code.", code="order_not_found")

    rows = list(Notification.objects.filter(order=order, user__isnull=True).order_by("-created_at", "-version"))
    result = [
        {
            "id": n.id,
            "type": n.type,
            "message": n.message,
            "orderId": n.order_id,
            "qrCodeId": n.qr_code_id,
            "isRead": n.is_read,
            "createdAt": n.created_at,
        }
        for n in rows
    ]
    if mark_read:
        _mark_read([n for n in rows if not n.is_read])
    return result


def _mark_read(rows) -> int:
    """Set isRead on each row with save(), so each change gets its SyncOutbox row."""
    with transaction.atomic():
        for n in rows:
            n.is_read = True
            n.save(update_fields=["is_read"])
    return len(rows)


def mark_notification_read(caller, *, notification_ids=None, mark_all=False):
    """LLD MarkNotificationRead. Someone else's notification is treated as not found."""
    _require_signed_in(caller)
    if not mark_all and not notification_ids:
        raise InvalidInput("Choose notifications to mark as read.", code="nothing_to_mark")
    if mark_all:
        rows = list(Notification.objects.filter(user=caller, is_read=False))
    else:
        wanted = set(notification_ids)
        found = list(Notification.objects.filter(user=caller, id__in=wanted))
        if len(found) != len(wanted):
            raise NotFound("That notification was not found.", code="notification_not_found")
        rows = [n for n in found if not n.is_read]
    marked = _mark_read(rows)
    return {
        "markedCount": marked,
        "unreadCount": Notification.objects.filter(user=caller, is_read=False).count(),
        "unreachableStoreIds": [],  # TODO(Sprint 2): known stores on other nodes, as in get_notifications
    }


# ---------------------------------------------------------------------------
# User service: push devices (LLD RegisterPushDevice, RemovePushDevice)
# ---------------------------------------------------------------------------
def push_device_to_dict(device):
    return {
        "id": device.id,
        "platform": device.platform,
        "createdAt": device.created_at,
        "lastSeenAt": device.last_seen_at,
    }


def register_push_device(caller, *, device_token, platform):
    """LLD RegisterPushDevice. A device only gets one account's notifications, so a token that belongs
    to another user (someone else signed in on this device) moves to the caller."""
    _require_signed_in(caller)
    if platform not in PLATFORMS:
        raise InvalidInput("Platform must be ios, android, or web.", code="platform_invalid")
    token = (device_token or "").strip()
    if not token or len(token) > MAX_DEVICE_TOKEN_LENGTH:
        raise InvalidInput("The device's push token is missing or too long.", code="device_token_invalid")

    with transaction.atomic():
        device = PushDevice.objects.select_for_update().filter(device_token=token).first()
        if device is not None and device.user_id == caller.id:
            device.last_seen_at = timezone.now()
            device.save(update_fields=["last_seen_at"])
        else:
            if device is not None:
                device.delete()  # synced delete, so other nodes stop sending the old account's pushes
            device = PushDevice(user=caller, device_token=token, platform=platform)
            device.save()
    return {"device": push_device_to_dict(device), "notificationsOptIn": caller.notifications_opt_in}


def remove_push_device(caller, *, device_token) -> bool:
    """LLD RemovePushDevice (EndSession also calls it). Another user's device is treated as not found."""
    _require_signed_in(caller)
    device = PushDevice.objects.filter(device_token=(device_token or "").strip(), user=caller).first()
    if device is None:
        raise NotFound("That device was not found.", code="device_not_found")
    device.delete()
    return True
