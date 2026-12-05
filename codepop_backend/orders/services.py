"""Order Management Module services (LLD > Order Management Module).

Order service:             create_order, get_order_info, update_order, get_store_orders, get_order_history
Payment service:           start_card_payment, confirm_card_payment, refund_payment, confirm_processor_refund,
                           process_queued_payments, amount_owed, is_paid_in_full, calculate_daily_revenue,
                           rerun_revenue_after_sync,
                           get_revenue_report, add_store_expense, get_store_expenses
Order completion service:  get_nearby_stores, report_user_location, verify_pickup_code, expire_cooler_orders,
                           advance_scheduled_orders, get_order_stats
Pickup devices:            issue_pickup_device_token, store_system_for_device (the cooler signs in as the store system)

Guests ("general users") have no login token. They prove an order is theirs with
its pickup code, as the LLD's GetOrderInfo / StartCardPayment describe.

The "store system" (the store's own jobs and cooler touchscreen) passes `STORE_SYSTEM` as the caller.
"""

import base64
import binascii
import json
import logging
import math
import secrets
import statistics
from collections import Counter
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core import signing
from django.core.cache import cache
from django.core.serializers.json import DjangoJSONEncoder
from django.db import IntegrityError, transaction
from django.db.models import Q, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from catalog.models import Drink, Inventory
from catalog.services import get_active_store, load_drinks, record_inventory_change, required_ingredients
from common import events
from common.errors import Conflict, InvalidInput, NotFound, NotPermitted, ProviderUnavailable, ServiceError
from common.geo import haversine_miles
from common.money import to_cents, to_money
from common.providers.payments import get_payment_provider
from common.sync import fan_out_query, known_store_fan_out, known_store_ids
from maintenance.services import store_can_fill_orders
from notifications import services as notifications
from users import keys, roles
from users.models import Store
from users.scope import is_staff_for_store, managers_for, stores_for

from . import config
from .hours import is_open_at, is_open_between, next_opening
from .models import (
    CoolerStatus,
    Order,
    OrderItem,
    OrderStatus,
    Payment,
    PickupCooler,
    QRCode,
    Refund,
    Revenue,
    StartMethod,
    StoreExpense,
)

logger = logging.getLogger("codepop.orders")

STORE_SYSTEM = object()  # caller for the store's own jobs and devices (LLD "the store system")
# Caller for the AI Chatbot's Remake service (chatbot/remakes.py). It checks who is asking before it calls
# create_order(), so a customer can get their own order remade. Never built from request data.
REMAKE_SERVICE = object()


class TooManyRequests(ServiceError):
    # TODO(Sprint 2): move to common.errors (Dev A); no 429 error exists there yet.
    status_code = 429
    default_code = "too_many_requests"


# ---------------------------------------------------------------------------
# Order completion service
# ---------------------------------------------------------------------------


def get_nearby_stores(latitude=None, longitude=None, limit=10, now=None):
    """LLD GetNearbyStores. The location is only used to sort; it is never saved."""
    if (latitude is None) != (longitude is None):
        raise InvalidInput("Send both latitude and longitude, or neither.", code="location_invalid")
    if latitude is not None and not (-90 <= float(latitude) <= 90 and -180 <= float(longitude) <= 180):
        raise InvalidInput("That location is not valid.", code="location_invalid")
    if not 1 <= int(limit) <= 50:
        raise InvalidInput("Limit must be between 1 and 50.", code="limit_invalid")

    now = now or timezone.now()
    stores = list(Store.objects.filter(is_active=True).prefetch_related("hours"))
    if latitude is not None:
        for s in stores:
            s.distance = haversine_miles(latitude, longitude, s.latitude, s.longitude)
        stores = sorted(stores, key=lambda s: s.distance)[: int(limit)]
    else:
        stores.sort(key=lambda s: s.name)

    result = []
    for s in stores:
        open_now = is_open_at(s, now)
        result.append(
            {
                "id": s.id,
                "name": s.name,
                "address": s.address,
                "latitude": s.latitude,
                "longitude": s.longitude,
                "timeZone": s.time_zone,
                "distanceMiles": round(s.distance, 1) if latitude is not None else None,
                "isOpenNow": open_now,
                "nextOpeningTime": None if open_now else next_opening(s, now),
                "estimatedReadyTime": now + config.prep_time(1) if open_now else None,
                # Not in the LLD's return list: lets the app offer only valid scheduled times.
                "hours": [
                    {"dayOfWeek": h.day_of_week, "openTime": h.open_time, "closeTime": h.close_time}
                    for h in sorted(s.hours.all(), key=lambda h: h.day_of_week)
                ],
            }
        )
    return result


def report_user_location(caller, order_id, latitude, longitude, pickup_code=None, now=None):
    """LLD ReportUserLocation. Starts a `geolocation` order once the customer is within 500 yards of the store.

    The location is only used for this check: never saved, logged, or put in an error message.
    """
    now = now or timezone.now()
    order, access = _find_order_for(caller, order_id, pickup_code)
    if access != "owner":
        raise NotPermitted("Only the person who placed this order can share their location for it.")
    try:
        latitude, longitude = float(latitude), float(longitude)
    except (TypeError, ValueError):
        latitude = longitude = None
    if latitude is None or not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        raise InvalidInput("That location is not valid.", code="location_invalid")
    if order.start_method != StartMethod.GEOLOCATION:
        raise Conflict("This order doesn't start by location. Press start instead.", code="not_geolocation_order")
    if order.status != OrderStatus.WAITING_TO_START:
        raise Conflict("This order isn't waiting to start.", code="order_not_waiting")
    if order.user_id and not order.user.location_opt_in:
        raise Conflict(
            "Location is turned off in your settings. Press start when you're close instead.", code="location_off"
        )
    interval = int(config.LOCATION_REPORT_INTERVAL.total_seconds())
    if not cache.add(f"orders:location-report:{order.id}", True, timeout=interval):
        raise TooManyRequests(f"Location updates are limited to one every {interval} seconds.")

    miles = haversine_miles(latitude, longitude, order.store.latitude, order.store.longitude)
    result = {"distanceMiles": round(miles, 2), "started": False, "reason": None, "message": None}
    if miles > config.GEOLOCATION_START_MILES:
        result.update(reason="too_far", message="We'll start your order when you're about 500 yards away.")
    elif not is_paid_in_full(order):
        result.update(reason="order_not_paid", message="Finish paying so we can start your order.")
    else:
        try:
            with transaction.atomic():
                update_order(STORE_SYSTEM, order.id, status=OrderStatus.IN_PROGRESS, now=now)
            result["started"] = True
        except Conflict as exc:  # refund under review, or the store's stock, machine, cooler, or hours
            result.update(reason=exc.code, message=exc.message)
    order.refresh_from_db()
    result["status"] = order.status
    return result


def _pickup_lock_key(store_id):
    return f"orders:pickup-locked:{store_id}"


def _record_wrong_pickup_code(store_id):
    """Count a wrong code; lock the store's touchscreen once there are too many in one window."""
    key = f"orders:pickup-failures:{store_id}"
    window = int(config.PICKUP_CODE_LOCKOUT.total_seconds())
    if cache.add(key, 1, timeout=window):
        failures = 1
    else:
        try:
            failures = cache.incr(key)
        except ValueError:  # the window expired between add() and incr()
            cache.set(key, 1, timeout=window)
            failures = 1
    if failures >= config.PICKUP_CODE_MAX_FAILURES:
        cache.set(_pickup_lock_key(store_id), True, timeout=window)
        cache.delete(key)


def verify_pickup_code(caller, store_id, pickup_code, now=None):
    """LLD VerifyPickupCode. Marks the store's `ready` order with this code as picked up and returns the
    cooler to unlock and the items to take.

    `pickup_code` is the code typed at the cooler, or the order's QR code data as the reader scanned it.
    The cooler's device signs in with a pickup device token (store_system_for_device).
    """
    if caller is not STORE_SYSTEM:
        raise NotPermitted("Only the store's cooler can check pickup codes.", code="not_store_system")
    if cache.get(_pickup_lock_key(store_id)):
        raise NotPermitted("Too many wrong codes. Try again in a minute.", code="pickup_locked")
    now = now or timezone.now()
    code = _pickup_code_from(pickup_code)
    with transaction.atomic():
        order = (
            Order.objects.select_for_update()
            .filter(store_id=store_id, pickup_code=code, status=OrderStatus.READY)
            .first()
        )
        if order is not None:
            result = update_order(STORE_SYSTEM, order.id, status=OrderStatus.PICKED_UP, now=now)
            qr = QRCode.objects.filter(order=order).first()
            if qr is not None:  # through save(), so the change syncs
                qr.used_at = now
                qr.save(update_fields=["used_at"])
            return {
                "orderId": result["id"],
                "coolerId": result["coolerId"],
                "coolerNumber": result["coolerNumber"],
                "items": result["items"],
            }
    # One message for "no such code" and "not ready", so codes can't be tested.
    _record_wrong_pickup_code(store_id)
    raise NotFound("That code doesn't match an order waiting for pickup.", code="pickup_code_invalid")


def _pickup_code_from(value):
    """The pickup code typed at the cooler, or the one inside a scanned QR code (signed when the order was made,
    so a forged one reads as no code). Anything unreadable counts as a wrong code."""
    value = (value or "").strip()
    if len(value) <= config.PICKUP_CODE_LENGTH:
        return value.upper()
    try:
        return str(signing.loads(value, salt="codepop.pickup").get("code", ""))
    except (signing.BadSignature, AttributeError):
        return ""


# ---------------------------------------------------------------------------
# Pickup devices: how the cooler's touchscreen or QR reader signs in as "the store system"
# ---------------------------------------------------------------------------

_PICKUP_DEVICE_KIND = "pickup_device"


def issue_pickup_device_token(caller, store_id, now=None):
    """Sets up a device as a store's pickup cooler (touchscreen or QR reader), so it can call VerifyPickupCode.

    Not an LLD function: the LLD says only "the store system" checks pickup codes. A manager or admin for the
    store (or a super_admin) does this once on the device. The token is signed with this node's key
    (users.keys), so the cooler keeps working while the store is offline, and every token stops working if
    the node's key is revoked. Returns the token, which the device keeps.
    """
    now = now or timezone.now()
    store = _staff_store(caller, store_id)
    if not store.is_active:
        raise NotFound("Store not found.", code="store_not_found")
    expires = now + config.PICKUP_DEVICE_VALID_FOR
    payload = {
        "kind": _PICKUP_DEVICE_KIND,
        "node": str(settings.NODE_ID),
        "store": str(store.id),
        "expires": int(expires.timestamp()),
    }
    body = base64.urlsafe_b64encode(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).decode()
    events.audit(caller, "issue_pickup_device", store, {"expires": expires.isoformat()})
    return {
        "deviceToken": f"{body}.{keys.sign(body.encode())}",
        "storeId": store.id,
        "storeName": store.name,
        "expiresAt": expires,
    }


def store_system_for_device(device_token, store_id, now=None):
    """STORE_SYSTEM when `device_token` is a pickup device token this node issued for `store_id` that hasn't
    expired; otherwise NotPermitted. The caller to pass to verify_pickup_code for a cooler's request."""
    now = now or timezone.now()
    refused = NotPermitted(
        "This cooler isn't set up to check pickup codes. Ask a manager to set it up again.",
        code="pickup_device_invalid",
    )
    body, _, signature = str(device_token or "").partition(".")
    try:
        payload = json.loads(base64.urlsafe_b64decode(body.encode()))
    except (binascii.Error, ValueError):
        raise refused from None
    if (
        not isinstance(payload, dict)
        or payload.get("kind") != _PICKUP_DEVICE_KIND
        or payload.get("node") != str(settings.NODE_ID)  # issued by this node, so it works offline
        or payload.get("store") != str(store_id)
        or not isinstance(payload.get("expires"), int)
        or payload["expires"] <= now.timestamp()
        or not keys.verify(settings.NODE_ID, body.encode(), signature)
    ):
        raise refused
    return STORE_SYSTEM


def expire_cooler_orders(store_id, now=None):
    """LLD ExpireCoolerOrders. Run once a minute by the store's node for its own coolers (orders/tasks.py).

    Reminds the customer once when an order has waited half of `config.COOLER_MAX_WAIT`, and throws it
    out when it has waited the whole time. A cooler that can't be updated is skipped until the next run.
    """
    now = now or timezone.now()
    max_wait = config.COOLER_MAX_WAIT
    result = {"remindedOrderIds": [], "thrownOutOrderIds": []}
    coolers = PickupCooler.objects.filter(
        store_id=store_id, status=CoolerStatus.IN_USE, occupied_since__lte=now - max_wait / 2
    ).select_related("current_order__user", "store")
    for cooler in coolers:
        order = cooler.current_order
        try:
            with transaction.atomic():
                if now - cooler.occupied_since >= max_wait:
                    update_order(STORE_SYSTEM, order.id, status=OrderStatus.THROWN_OUT, now=now)
                    _notify_managers(
                        cooler.store,
                        order,
                        f"Order {order.pickup_code} waited too long and was thrown out. "
                        f"Please empty cooler {cooler.cooler_number}.",
                    )
                    result["thrownOutOrderIds"].append(order.id)
                elif not notifications.recently_notified(
                    order.user, notifications.PICKUP_REMINDER, since=cooler.occupied_since, order=order
                ):
                    left = int((cooler.occupied_since + max_wait - now).total_seconds() // 60)
                    notifications.notify(
                        [order.user] if order.user_id else [],
                        notifications.PICKUP_REMINDER,
                        f"Your order is waiting in cooler {cooler.cooler_number}. "
                        f"Pick it up within {left} minutes or it will be thrown out.",
                        store=cooler.store,
                        order=order,
                    )
                    result["remindedOrderIds"].append(order.id)
        except ServiceError as exc:  # e.g. picked up while this job ran
            logger.warning("ExpireCoolerOrders skipped cooler %s: %s", cooler.id, exc.code)
    return result


def _notify_managers(store, order, message, *, once_since=None):
    """Tell the store's managers about an order. With `once_since`, skip if they were already told since then.

    Never sent without recipients: a notification with no user is readable by the order's customer.
    """
    managers = list(managers_for(store))
    if not managers:
        return
    if once_since is not None and any(
        notifications.recently_notified(m, notifications.OTHER, since=once_since, order=order) for m in managers
    ):
        return
    notifications.notify(managers, notifications.OTHER, message, store=store, order=order)


def estimated_make_time(store_id):
    """LLD Order completion service: the store's average make time over its last 50 counted orders, times the
    orders already in progress plus one. A store with no finished orders yet uses `config.prep_time(1)`."""
    recent = list(
        Order.objects.filter(store_id=store_id, started_at__isnull=False, ready_at__isnull=False)
        .order_by("-started_at")
        .values_list("started_at", "ready_at")[:50]
    )
    average = sum((ready - started for started, ready in recent), timedelta()) / len(recent) if recent else None
    in_progress = Order.objects.filter(store_id=store_id, status=OrderStatus.IN_PROGRESS).count()
    return (average or config.prep_time(1)) * (in_progress + 1)


def advance_scheduled_orders(store_id, now=None):
    """LLD AdvanceScheduledOrders. Run once a minute by the store's node for its own orders (orders/tasks.py).

    Moves `scheduled` orders to `waiting_to_start` within 15 minutes of their start time, and starts
    `waiting_to_start` ones when it arrives. An order that can't move is skipped until the next run.
    """
    now = now or timezone.now()
    make_time = estimated_make_time(store_id)
    result = {"waitingOrderIds": [], "startedOrderIds": [], "canceledOrderIds": []}
    orders = Order.objects.filter(
        store_id=store_id,
        start_method=StartMethod.SCHEDULED_TIME,
        status__in=[OrderStatus.SCHEDULED, OrderStatus.WAITING_TO_START],
    ).select_related("store", "user")
    for order in orders:
        start_at = order.scheduled_ready_time - make_time
        try:
            with transaction.atomic():
                if order.status == OrderStatus.SCHEDULED and start_at <= now + config.SCHEDULED_ORDER_LEAD:
                    update_order(STORE_SYSTEM, order.id, status=OrderStatus.WAITING_TO_START, now=now)
                    order.status = OrderStatus.WAITING_TO_START
                    result["waitingOrderIds"].append(order.id)
                if order.status == OrderStatus.WAITING_TO_START and start_at <= now:
                    outcome = _start_scheduled_order(order, start_at, now)
                    if outcome:
                        result[outcome].append(order.id)
        except ServiceError as exc:
            logger.warning("AdvanceScheduledOrders skipped order %s: %s", order.id, exc.code)
    return result


# The store's own checks that a scheduled order waits out, telling the managers (LLD AdvanceScheduledOrders step 5).
STORE_CANT_START = {"ingredient_out_of_stock", "no_machine_available", "no_free_cooler", "store_closed"}


def _start_scheduled_order(order, start_at, now):
    """Start a due scheduled order, or say why not. Returns the result key it belongs under, if any."""
    if not is_paid_in_full(order):
        if now >= order.scheduled_ready_time + config.UNPAID_SCHEDULED_ORDER_GRACE:
            update_order(STORE_SYSTEM, order.id, status=OrderStatus.CANCELED, now=now)
            return "canceledOrderIds"
        if not notifications.recently_notified(order.user, notifications.OTHER, since=start_at, order=order):
            notifications.notify(
                [order.user] if order.user_id else [],
                notifications.OTHER,
                f"Your order at {order.store.name} is ready to start, but it isn't paid yet. "
                "Finish paying so we can make it, or it will be canceled.",
                store=order.store,
                order=order,
            )
        return None
    try:
        with transaction.atomic():
            update_order(STORE_SYSTEM, order.id, status=OrderStatus.IN_PROGRESS, now=now)
    except Conflict as exc:
        if exc.code == "refund_pending":
            return None  # waits for staff to review the refund
        if exc.code not in STORE_CANT_START:
            raise
        _notify_managers(
            order.store, order, f"Scheduled order {order.pickup_code} can't start: {exc.message}", once_since=start_at
        )
        return None
    return "startedOrderIds"


# ---------------------------------------------------------------------------
# Order service
# ---------------------------------------------------------------------------


def _load_items(items):
    """[(drink_id, quantity)] -> [(Drink, quantity)], validated."""
    if not items:
        raise InvalidInput("Your cart is empty.", code="no_items")
    counts = Counter()
    for drink_id, quantity in items:
        if int(quantity) <= 0:
            raise InvalidInput("Quantities must be at least 1.", code="quantity_invalid")
        counts[str(drink_id)] += int(quantity)
    if sum(counts.values()) > config.MAX_ITEMS_PER_ORDER:
        raise InvalidInput(f"An order can have at most {config.MAX_ITEMS_PER_ORDER} drinks.", code="too_many_items")
    drinks = {str(d.id): d for d in Drink.objects.filter(id__in=counts, is_active=True).prefetch_related("ingredients")}
    if len(drinks) != len(counts):
        raise InvalidInput("One of the drinks in your cart is no longer available.", code="drink_not_found")
    return [(drinks[i], q) for i, q in counts.items()]


def _check_stock(store, items, lock=False):
    """Raise if the store can't make these drinks. Returns the needed amounts and inventory rows."""
    needed = required_ingredients(items)
    rows = Inventory.objects.filter(store=store, ingredient_id__in=needed).select_related("ingredient")
    if lock:
        rows = rows.select_for_update()
    inventory = {inv.ingredient_id: inv for inv in rows}
    missing = [
        ing_id for ing_id, amount in needed.items() if ing_id not in inventory or inventory[ing_id].quantity < amount
    ]
    if missing:
        names = sorted(inv.ingredient.name for i, inv in inventory.items() if i in missing)
        detail = f" ({', '.join(names)})" if names else ""
        raise Conflict(
            f"This store is out of an ingredient you picked{detail}. Try another store or change the drink.",
            code="ingredient_out_of_stock",
            details={"missingIngredientIds": [str(m) for m in missing]},
        )
    return needed, inventory


def _new_pickup_code(store):
    active = set(
        Order.objects.filter(store=store).exclude(status__in=OrderStatus.FINISHED).values_list("pickup_code", flat=True)
    )
    for _ in range(50):
        code = "".join(secrets.choice(config.PICKUP_CODE_ALPHABET) for _ in range(config.PICKUP_CODE_LENGTH))
        if code not in active:
            return code
    raise Conflict("Couldn't create a pickup code. Please try again.", code="pickup_code_exhausted")


def _price(items, free=False):
    subtotal = sum((drink.base_price * qty for drink, qty in items), Decimal("0"))
    if free:
        return Decimal("0.00"), Decimal("0.00")
    tax = to_money(subtotal * Decimal(str(settings.STORE_TAX_RATE)))
    return tax, to_money(subtotal + tax)


@transaction.atomic
def create_order(caller, *, store_id, items, start_method, scheduled_ready_time=None, original_order_id=None, now=None):
    """LLD CreateOrder. The order is created unpaid; it can't start until it's paid in full."""
    now = now or timezone.now()
    store = get_active_store(store_id)
    if start_method not in StartMethod.ALL:
        raise InvalidInput("Choose when to start the order.", code="start_method_invalid")
    loaded = _load_items(items)
    prep = config.prep_time(sum(q for _, q in loaded))

    if start_method == StartMethod.SCHEDULED_TIME:
        if scheduled_ready_time is None or scheduled_ready_time <= now + prep:
            raise InvalidInput(
                "Pick a ready time far enough in the future to make your order.", code="scheduled_time_invalid"
            )
        if not is_open_between(store, scheduled_ready_time - prep, scheduled_ready_time):
            raise InvalidInput("The store is closed at that time. Pick a time when it's open.", code="store_closed")
    else:
        if scheduled_ready_time is not None:
            raise InvalidInput("Only scheduled orders take a ready time.", code="scheduled_time_invalid")
        if start_method == StartMethod.START_BUTTON and not is_open_between(store, now, now + prep):
            raise InvalidInput(
                "This store is closed or closes before your order would be ready. Schedule it for later instead.",
                code="store_closed",
            )
        asker = None if caller is REMAKE_SERVICE else caller  # the Remake service checks the owner's setting
        if start_method == StartMethod.GEOLOCATION and asker is not None and not asker.location_opt_in:
            raise InvalidInput("Turn on location in your settings to start orders automatically.", code="location_off")

    original, owner = None, caller
    if original_order_id is not None:
        # Store staff, or the AI Chatbot's Remake service (RequestRemake), which has checked who is asking.
        original = Order.objects.filter(id=original_order_id).first()
        if original is None:
            raise NotFound("Original order not found.", code="order_not_found")
        if caller is not REMAKE_SERVICE and (
            caller is None
            or caller.role not in roles.ORDER_STAFF_ROLES
            or not is_staff_for_store(caller, original.store_id)
        ):
            raise NotPermitted("Only support staff can create a remake.")
        if original.store_id != store.id:
            raise InvalidInput("A remake is made at the original order's store.", code="remake_wrong_store")
        if original.original_order_id is not None or original.remakes.exists():
            raise Conflict("This order was already remade.", code="already_remade")
        if original.status not in (OrderStatus.READY, OrderStatus.PICKED_UP, OrderStatus.THROWN_OUT):
            raise Conflict("Only finished orders can be remade.", code="not_remakeable")
        owner = original.user

    _check_stock(store, loaded)
    tax, total = _price(loaded, free=original is not None)

    for attempt in range(3):
        try:
            with transaction.atomic():
                order = Order(
                    user=owner,
                    store=store,
                    status=(
                        OrderStatus.SCHEDULED
                        if start_method == StartMethod.SCHEDULED_TIME
                        else OrderStatus.WAITING_TO_START
                    ),
                    start_method=start_method,
                    scheduled_ready_time=scheduled_ready_time,
                    pickup_code=_new_pickup_code(store),
                    tax_amount=tax,
                    total_price=total,
                    original_order=original,
                    created_at=now,
                )
                order.save()
                break
        except IntegrityError:  # two orders picked the same code at once
            if attempt == 2:
                raise
    for drink, qty in loaded:
        OrderItem(
            order=order, drink=drink, quantity=qty, unit_price=Decimal(0) if original else drink.base_price
        ).save()
    ready_by = scheduled_ready_time or now
    QRCode(
        order=order,
        qr_code_data=signing.dumps({"order": str(order.id), "code": order.pickup_code}, salt="codepop.pickup"),
        expiration_time=ready_by + config.QR_CODE_VALID_FOR,
    ).save()
    events.order_updated(order, "Order placed")
    return order


def _find_order_for(caller, order_id, pickup_code=None, *, lock=False, code_may_pay_only=False):
    """The order if the caller may see it, else NotFound (callers can't learn which ids exist).

    Returns (order, access) where access is:
      "owner" - the signed-in user who placed it, or anyone with the code for a guest order
      "staff" - manager/admin for the order's store, or a super_admin
      "payer" - someone with the code for an account user's order (split bill: may only pay)
      "system" - the store system (STORE_SYSTEM)
    """
    qs = Order.objects.select_related("store")
    if lock:
        qs = qs.select_for_update(of=("self",))
    order = qs.filter(id=order_id).first()
    if order is None:
        raise NotFound("Order not found.", code="order_not_found")
    if caller is STORE_SYSTEM:
        return order, "system"
    if caller is not None and order.user_id == caller.id:
        return order, "owner"
    if caller is not None and caller.role in roles.ORDER_STAFF_ROLES and is_staff_for_store(caller, order.store_id):
        return order, "staff"
    if pickup_code and secrets.compare_digest(pickup_code.strip().upper(), order.pickup_code):
        if order.user_id is None:
            return order, "owner"  # guest orders: the pickup code is the proof of ownership
        if code_may_pay_only:
            return order, "payer"
    raise NotFound("Order not found.", code="order_not_found")


def amount_owed(order) -> Decimal:
    paid = order.payments.filter(payment_status__in=[Payment.SUCCESSFUL, Payment.PENDING, Payment.QUEUED]).aggregate(
        s=Sum("amount")
    )["s"] or Decimal("0")
    refunded = _completed_refunds(order)
    return max(to_money(order.total_price - paid + refunded), Decimal("0.00"))


def _completed_refunds(order) -> Decimal:
    return Refund.objects.filter(payment__order=order, status=Refund.COMPLETED).aggregate(s=Sum("amount"))[
        "s"
    ] or Decimal("0")


def is_paid_in_full(order) -> bool:
    """LLD: successful payments minus completed refunds add up to at least totalPrice."""
    if order.total_price == 0:
        return True
    paid = order.payments.filter(payment_status=Payment.SUCCESSFUL).aggregate(s=Sum("amount"))["s"] or Decimal("0")
    return paid - _completed_refunds(order) >= order.total_price


def get_order_info(caller, order_id, pickup_code=None):
    """LLD GetOrderInfo."""
    order, access = _find_order_for(caller, order_id, pickup_code)
    return order_to_dict(order, include_code=access in ("owner", "staff"), viewer=caller)


_NO_VIEWER = object()


def order_to_dict(order, include_code=False, viewer=_NO_VIEWER):
    """The order for the app. With `viewer` (a User, or None for a guest), `payment.canResume` says whether
    that payer has a card payment to finish, so the app shows Pay even when nothing more is owed."""
    items = list(order.items.all())
    drinks = {d["id"]: d for d in load_drinks([i.drink_id for i in items])}
    payments = list(order.payments.all())
    refunded = sum((r.amount for p in payments for r in p.refunds.all() if r.status == Refund.COMPLETED), Decimal("0"))
    data = {
        "id": order.id,
        "userId": order.user_id,
        "storeId": order.store_id,
        "storeName": order.store.name,
        "status": order.status,
        "startMethod": order.start_method,
        "scheduledReadyTime": order.scheduled_ready_time,
        "taxAmount": order.tax_amount,
        "subtotal": order.total_price - order.tax_amount,
        "totalPrice": order.total_price,
        "originalOrderId": order.original_order_id,
        "createdAt": order.created_at,
        "startedAt": order.started_at,
        "readyAt": order.ready_at,
        "pickedUpAt": order.picked_up_at,
        "estimatedReadyTime": _estimated_ready(order, items),
        "items": [{"drink": drinks.get(i.drink_id), "quantity": i.quantity, "unitPrice": i.unit_price} for i in items],
        "payment": {
            "amountPaid": sum((p.amount for p in payments if p.payment_status == Payment.SUCCESSFUL), Decimal("0")),
            "amountRefunded": refunded,
            "amountOwed": amount_owed(order),
            "isPaidInFull": is_paid_in_full(order),
            "payments": [
                {"id": p.id, "amount": p.amount, "paymentMethod": p.payment_method, "paymentStatus": p.payment_status}
                for p in payments
            ],
            "canResume": viewer is not _NO_VIEWER
            and not order.started_at
            and order.status != OrderStatus.CANCELED
            and _unfinished_payment(order, viewer) is not None,
        },
    }
    if include_code:
        data["pickupCode"] = order.pickup_code
        qr = getattr(order, "qr_code", None)
        data["qrCodeData"] = qr.qr_code_data if qr else None
        data["coolerId"] = order.cooler_id
        data["coolerNumber"] = order.cooler.cooler_number if order.cooler_id else None
    return data


ORDER_HISTORY_PER_STORE = 50
_CODE_FIELDS = ("pickupCode", "qrCodeData", "coolerId", "coolerNumber")


@fan_out_query
def order_history_at(store_id, user, *, limit=ORDER_HISTORY_PER_STORE):
    """GetOrderHistory step 1 at one store: the user's newest orders there, as JSON values.

    Runs on the node that holds the store's orders, or on a peer with its backup copy
    (common.sync.known_store_fan_out). JSON values, so local and remote answers merge the same way.
    """
    if user is None:
        return []
    orders = (
        Order.objects.filter(store_id=store_id, user=user)
        .select_related("store", "cooler", "qr_code")
        .prefetch_related("items", "payments__refunds")
        .order_by("-created_at")[: max(1, min(int(limit), ORDER_HISTORY_PER_STORE))]
    )
    return [json.loads(json.dumps(order_to_dict(o, include_code=True), cls=DjangoJSONEncoder)) for o in orders]


def get_order_history(caller, user_id):
    """LLD GetOrderHistory (User Management > Recommendation service; built here because it reads orders).

    Searches the user's known stores (common.sync.known_store_fan_out) and merges their orders newest first.
    A store that can't be reached is listed in `unreachableStoreIds`. Pickup codes, QR codes and coolers are
    only shown to the user and to staff for the order's store (LLD GetOrderInfo Returns).

    Beyond the LLD (team decision): the user's orders at other stores that this node already holds (its
    region's backup copies, or every store on a one-node dev setup) are listed too, so they don't vanish.
    """
    if caller is None:
        raise NotPermitted("Please sign in.", code="sign_in_required")
    is_self = str(caller.id) == str(user_id)
    if not is_self and caller.role not in (roles.ADMIN, roles.SUPER_ADMIN):
        raise NotPermitted("You can only see your own orders.", code="not_permitted")
    user = get_user_model().objects.filter(id=user_id).first()
    # An admin outside the user's home store sees "not found", as for any out-of-scope read.
    if user is None or not (is_self or (user.home_store_id and is_staff_for_store(caller, user.home_store_id))):
        raise NotFound("User not found.", code="user_not_found")

    result = known_store_fan_out(user, order_history_at, limit=ORDER_HISTORY_PER_STORE)
    found = {str(o["id"]): o for o in result.items}
    known = known_store_ids(user)
    held_here = Order.objects.filter(user=user).exclude(store_id__in=known).values_list("store_id", flat=True)
    for store_id in set(held_here):
        for order in order_history_at(store_id, user):
            found.setdefault(str(order["id"]), order)
    orders = sorted(found.values(), key=lambda o: parse_datetime(o["createdAt"]), reverse=True)
    if not is_self:
        for order in orders:
            if not is_staff_for_store(caller, order["storeId"]):
                for key in _CODE_FIELDS:
                    order.pop(key, None)
    return {"orders": orders, "unreachableStoreIds": [str(s) for s in result.unreachable_store_ids]}


def _estimated_ready(order, items):
    count = sum(i.quantity for i in items)
    if order.started_at:
        return order.started_at + config.prep_time(count)
    return order.scheduled_ready_time


@transaction.atomic
def update_order(
    caller,
    order_id,
    *,
    status=None,
    add_items=None,
    remove_items=None,
    start_method=None,
    scheduled_ready_time=None,
    cooler_id=None,
    pickup_code=None,
    now=None,
):
    """LLD UpdateOrder. `cooler_id` is the LLD's CoolerID: required with `ready`, and only set by staff
    or the store system."""
    now = now or timezone.now()
    order, access = _find_order_for(caller, order_id, pickup_code, lock=True)
    is_customer = access == "owner"
    if cooler_id is not None and status != OrderStatus.READY:
        raise InvalidInput("A cooler is only chosen when the order is ready.", code="cooler_without_ready")

    if add_items or remove_items or start_method or scheduled_ready_time:
        _change_items_and_timing(order, add_items, remove_items, start_method, scheduled_ready_time, now)

    if status is not None:
        if status not in OrderStatus.TRANSITIONS.get(order.status, set()):
            raise Conflict(
                f"An order that is {order.status.replace('_', ' ')} can't move to {status.replace('_', ' ')}.",
                code="status_change_not_allowed",
            )
        if access == "staff" and caller.role == roles.SUPER_ADMIN and status != OrderStatus.CANCELED:
            # LLD UpdateOrder: staff for the order's store change its status; a super_admin may only cancel.
            raise NotPermitted("Super admins can only cancel orders.", code="super_admin_cancel_only")
        if status == OrderStatus.IN_PROGRESS:
            if is_customer and order.start_method != StartMethod.START_BUTTON:
                raise NotPermitted("This order starts automatically.", code="not_start_button")
            _start_order(order, now)
        elif status == OrderStatus.CANCELED:
            _cancel_order(order, caller, staff=access == "staff")
        elif status == OrderStatus.WAITING_TO_START:
            if is_customer:
                raise NotPermitted("Scheduled orders move forward automatically.")
            order.status = status
            order.save(update_fields=["status"])
        else:
            if is_customer:
                raise NotPermitted("The store updates this order when it's ready and picked up.")
            if status == OrderStatus.READY:
                _place_in_cooler(order, cooler_id, now)
            else:
                _take_out_of_cooler(order, status, now)
        if status == OrderStatus.READY:
            # The pickup Notification carries the QR code, so it replaces the plain order update.
            notifications.notify(
                [order.user] if order.user_id else [],
                notifications.ORDER_UPDATE,
                f"Your order is ready in cooler {order.cooler.cooler_number}.",
                store=order.store,
                order=order,
                qr_code=getattr(order, "qr_code", None),
            )
        else:
            events.order_updated(order, f"Status changed to {order.status}")
    return order_to_dict(order, include_code=True, viewer=None if caller is STORE_SYSTEM else caller)


def _change_items_and_timing(order, add_items, remove_items, start_method, scheduled_ready_time, now):
    if order.started_at:
        raise Conflict("This order has already started.", code="order_already_started")
    if order.status == OrderStatus.CANCELED:
        raise Conflict("This order was canceled.", code="order_canceled")
    if add_items or remove_items:
        if order.original_order_id is not None:
            raise Conflict("Remakes can't be changed.", code="remake_locked")
        if order.payments.filter(payment_status=Payment.SUCCESSFUL).exists():
            raise Conflict(
                "This order is already paid. Cancel it and order again to change drinks.", code="order_already_paid"
            )
        if order.payments.filter(payment_status__in=[Payment.PENDING, Payment.QUEUED]).exists():
            # The pending payment's amount was fixed when it started; changing items would over- or under-charge.
            raise Conflict(
                "A payment for this order is in progress. Wait for it to finish.", code="payment_in_progress"
            )
    if add_items:
        current = sum(i.quantity for i in order.items.all())
        loaded = _load_items(add_items)
        if current + sum(q for _, q in loaded) > config.MAX_ITEMS_PER_ORDER:
            raise InvalidInput(f"An order can have at most {config.MAX_ITEMS_PER_ORDER} drinks.", code="too_many_items")
        for drink, qty in loaded:
            item = order.items.filter(drink=drink).first()
            if item:
                item.quantity += qty
                item.save(update_fields=["quantity"])
            else:
                OrderItem(order=order, drink=drink, quantity=qty, unit_price=drink.base_price).save()
    if remove_items:
        # One row at a time: a queryset delete skips the tombstone and outbox row, so other nodes would
        # never hear about it (CLAUDE.md "Deleting a synced row").
        for item in order.items.filter(drink_id__in=remove_items):
            item.delete()
        if not order.items.exists():
            raise InvalidInput("An order needs at least one drink. Cancel it instead.", code="no_items")
    if start_method or scheduled_ready_time:
        new_method = start_method or order.start_method
        if new_method == StartMethod.SCHEDULED_TIME:
            if not scheduled_ready_time:
                raise InvalidInput("Pick a ready time.", code="scheduled_time_invalid")
            count = sum(i.quantity for i in order.items.all())
            prep = config.prep_time(count)
            if scheduled_ready_time <= now + prep or not is_open_between(
                order.store, scheduled_ready_time - prep, scheduled_ready_time
            ):
                raise InvalidInput("The store is closed at that time.", code="store_closed")
            order.status, order.scheduled_ready_time = OrderStatus.SCHEDULED, scheduled_ready_time
        else:
            order.status, order.scheduled_ready_time = OrderStatus.WAITING_TO_START, None
        order.start_method = new_method
    items = [(i.drink, i.quantity) for i in order.items.select_related("drink")]
    order.tax_amount, order.total_price = _price(items, free=order.original_order_id is not None)
    order.save()


def _start_order(order, now):
    if not is_paid_in_full(order):
        raise Conflict("Finish paying before starting your order.", code="order_not_paid")
    if Refund.objects.filter(payment__order=order, status__in=[Refund.REQUESTED, Refund.APPROVED]).exists():
        raise Conflict("A refund for this order is waiting for review.", code="refund_pending")
    items = [(i.drink, i.quantity) for i in order.items.select_related("drink").prefetch_related("drink__ingredients")]
    if not is_open_between(order.store, now, now + config.prep_time(sum(q for _, q in items))):
        raise Conflict("The store is closed or closes before your order would be ready.", code="store_closed")
    needed, inventory = _check_stock(order.store, items, lock=True)
    if not store_can_fill_orders(order.store_id):
        raise Conflict("The store's machines can't make drinks right now.", code="no_machine_available")
    # Lock the store's active coolers so two orders can't both start against the last free one.
    coolers = list(PickupCooler.objects.select_for_update().filter(store=order.store, is_active=True))
    empty = sum(1 for c in coolers if c.status == CoolerStatus.EMPTY)
    if empty <= Order.objects.filter(store=order.store, status=OrderStatus.IN_PROGRESS).count():
        raise Conflict("All pickup coolers are full. Try again in a few minutes.", code="no_free_cooler")
    order.status, order.started_at = OrderStatus.IN_PROGRESS, now
    order.save(update_fields=["status", "started_at"])
    for ingredient_id, amount in needed.items():
        record_inventory_change(inventory[ingredient_id], -amount, "order", order=order)


def _place_in_cooler(order, cooler_id, now):
    """`ready`: the order was put in an empty cooler at its own store."""
    if cooler_id is None:
        raise InvalidInput("Choose the cooler the order was placed in.", code="cooler_required")
    cooler = PickupCooler.objects.select_for_update().filter(id=cooler_id, store=order.store, is_active=True).first()
    if cooler is None:
        raise NotFound("Cooler not found.", code="cooler_not_found")
    if cooler.status != CoolerStatus.EMPTY:
        raise Conflict(f"Cooler {cooler.cooler_number} isn't empty.", code="cooler_in_use")
    cooler.status, cooler.current_order, cooler.occupied_since = CoolerStatus.IN_USE, order, now
    cooler.save(update_fields=["status", "current_order", "occupied_since"])
    order.status, order.ready_at, order.cooler = OrderStatus.READY, now, cooler
    order.save(update_fields=["status", "ready_at", "cooler"])


def _take_out_of_cooler(order, status, now):
    """`picked_up` / `thrown_out`: the order left its cooler, which is free again. `coolerId` stays as history."""
    cooler = PickupCooler.objects.select_for_update().filter(id=order.cooler_id, current_order=order).first()
    if cooler is not None:
        cooler.status, cooler.current_order, cooler.occupied_since = CoolerStatus.EMPTY, None, None
        cooler.save(update_fields=["status", "current_order", "occupied_since"])
    order.status = status
    if status == OrderStatus.PICKED_UP:
        order.picked_up_at = now
    order.save(update_fields=["status", "picked_up_at"])


def _cancel_order(order, caller, staff):
    order.status = OrderStatus.CANCELED
    order.save(update_fields=["status"])
    for payment in order.payments.select_for_update().filter(payment_status=Payment.SUCCESSFUL):
        # Complete refunds that were already requested/approved instead of refunding twice (LLD UpdateOrder).
        for open_refund in payment.refunds.filter(status__in=[Refund.REQUESTED, Refund.APPROVED]):
            refund_payment(payment, open_refund)
        refunded = payment.refunds.exclude(status=Refund.DENIED).aggregate(s=Sum("amount"))["s"] or Decimal("0")
        if refunded < payment.amount:
            refund_payment(payment)
    if staff:
        events.audit(caller, "cancel_order", order)


# ---------------------------------------------------------------------------
# Payment service
# ---------------------------------------------------------------------------


@transaction.atomic
def start_card_payment(caller, order_id, amount=None, pickup_code=None):
    """LLD StartCardPayment. The amount always comes from the order on the server.

    A payer who already has an unfinished card payment on the order (one ProcessQueuedPayments started, or a
    checkout they closed) gets that payment back to finish instead of a new one (`resumed` is True).
    """
    order, access = _find_order_for(caller, order_id, pickup_code, lock=True, code_may_pay_only=True)
    if order.started_at or order.status == OrderStatus.CANCELED:
        raise Conflict("This order can't be paid for anymore.", code="order_closed")
    if not store_can_fill_orders(order.store_id):
        # Checked again when the order starts. Asking here too means nobody pays for a drink that can't be made.
        raise Conflict("The store's machines can't make drinks right now.", code="no_machine_available")
    unfinished = _unfinished_payment(order, caller)
    if unfinished is not None:
        resumed = _resume_payment(order, unfinished, amount)
        if resumed is not None:
            return resumed
    owed = amount_owed(order)
    if owed <= 0:
        raise Conflict("Nothing is owed on this order.", code="nothing_owed")
    amount = to_money(amount) if amount is not None else owed
    if amount < Decimal(config.MIN_CARD_PAYMENT) or amount > owed:
        raise InvalidInput(f"Pay between ${config.MIN_CARD_PAYMENT} and ${owed}.", code="amount_invalid")

    payment = Payment(
        order=order,
        user=caller if caller is not None else None,
        amount=amount,
        payment_method=Payment.CARD,
        payment_status=Payment.PENDING,
    )
    provider = get_payment_provider()
    try:
        intent = provider.create_intent(
            amount_cents=to_cents(amount),
            currency=settings.PAYMENT_CURRENCY,
            metadata={"order_id": str(order.id), "store_id": str(order.store_id), "payment_id": str(payment.id)},
            idempotency_key=str(payment.id),
        )
    except ProviderUnavailable:
        # LLD step 5: keep the order alive; ProcessQueuedPayments() finishes it later.
        payment.payment_status = Payment.QUEUED
        payment.save()
        return {
            "payment": payment,
            "clientSecret": None,
            "amountOwed": amount_owed(order),
            "provider": provider.name,
            "resumed": False,
        }
    payment.processor_payment_id = intent.id
    payment.save()
    return {
        "payment": payment,
        "clientSecret": intent.client_secret,
        "amountOwed": amount_owed(order),
        "provider": provider.name,
        "resumed": False,
    }


# PaymentIntent statuses that mean Stripe is still waiting for the customer to pay.
_INTENT_AWAITING_CUSTOMER = ("requires_payment_method", "requires_confirmation", "requires_action")


def _unfinished_payment(order, payer):
    """The newest unfinished card payment this payer started on the order: pending, or queued while the
    processor couldn't be reached (a guest's payments have no user)."""
    payments = order.payments.filter(payment_method=Payment.CARD).filter(
        Q(payment_status=Payment.PENDING, processor_payment_id__isnull=False) | Q(payment_status=Payment.QUEUED)
    )
    payments = payments.filter(user=payer) if payer is not None else payments.filter(user__isnull=True)
    return payments.order_by("-created_at").first()


def _resume_payment(order, payment, amount):
    """StartCardPayment for a payer with an unfinished payment. A queued payment is started now if the processor
    can be reached. For a pending one, asks the processor where that payment stands:
    still waiting for the customer, it is handed back with its client secret, so there is only ever one live
    PaymentIntent and nothing can be charged twice. Already paid or processing, it is confirmed. Returns None
    when the old payment turned out to have failed, so a new one is started.
    """
    if amount is not None and to_money(amount) != payment.amount:
        raise Conflict(
            f"You already started a ${payment.amount} payment for this order. Finish that one first.",
            code="payment_in_progress",
        )
    provider = get_payment_provider()
    if payment.payment_status == Payment.QUEUED:
        # Don't make the customer wait for ProcessQueuedPayments(): try the processor again now.
        try:
            client_secret = _start_queued_intent(order, payment, timezone.now()).client_secret
        except ProviderUnavailable:
            client_secret = None  # still down: the payment stays queued and the app says so
        return {
            "payment": payment,
            "clientSecret": client_secret,
            "amountOwed": amount_owed(order),
            "provider": provider.name,
            "resumed": True,
        }
    intent = provider.retrieve_intent(payment.processor_payment_id)
    if intent.status not in _INTENT_AWAITING_CUSTOMER:
        # Not confirm_card_payment(): its mismatch error would roll back the failed mark and audit entry here.
        _confirm_card_payment(payment.processor_payment_id)
        payment.refresh_from_db()
        if payment.payment_status == Payment.FAILED:
            return None
    return {
        "payment": payment,
        "clientSecret": intent.client_secret if intent.status in _INTENT_AWAITING_CUSTOMER else None,
        "amountOwed": amount_owed(order),
        "provider": provider.name,
        "resumed": True,
    }


_PAYMENT_MISMATCH = object()


def confirm_card_payment(processor_payment_id):
    """LLD ConfirmCardPayment. Safe to call from both the app and the webhook; never trusts a status it is sent."""
    result = _confirm_card_payment(processor_payment_id)
    if result is _PAYMENT_MISMATCH:
        # Raised after the transaction commits, so the failed payment and its audit entry are kept.
        raise Conflict("The payment didn't match the order.", code="payment_mismatch")
    return result


@transaction.atomic
def _confirm_card_payment(processor_payment_id):
    order_id = (
        Payment.objects.filter(processor_payment_id=processor_payment_id).values_list("order_id", flat=True).first()
    )
    if order_id is None:
        raise NotFound("Payment not found.", code="payment_not_found")
    # Lock the order first, then the payment (the same order a cancel uses), so a cancel and a
    # confirmation running at the same time can't both skip the refund.
    Order.objects.select_for_update().filter(id=order_id).first()
    payment = Payment.objects.select_for_update().select_related("order").get(processor_payment_id=processor_payment_id)
    if payment.payment_status in (Payment.SUCCESSFUL, Payment.FAILED):
        return {"payment": payment, "isPaidInFull": is_paid_in_full(payment.order)}

    intent = get_payment_provider().retrieve_intent(processor_payment_id)
    order = payment.order
    if (
        intent.amount_cents != to_cents(payment.amount)
        or intent.currency != settings.PAYMENT_CURRENCY
        or intent.metadata.get("order_id") != str(order.id)
    ):
        payment.payment_status = Payment.FAILED
        payment.save(update_fields=["payment_status"])
        events.audit(None, "payment_mismatch", payment, {"intent": intent.id}, store=order.store)
        return _PAYMENT_MISMATCH

    if intent.status == "succeeded":
        payment.payment_status, payment.created_at = Payment.SUCCESSFUL, timezone.now()
    elif intent.status in ("canceled", "requires_payment_method"):
        payment.payment_status = Payment.FAILED
    payment.save(update_fields=["payment_status", "created_at"])

    if payment.payment_status == Payment.SUCCESSFUL and order.status == OrderStatus.CANCELED:
        refund_payment(payment)  # LLD step 5: paid after canceling
    message = {
        Payment.SUCCESSFUL: "Payment received",
        Payment.FAILED: "Payment failed, please try again",
    }.get(payment.payment_status, "Payment processing")
    events.order_updated(order, message)
    return {"payment": payment, "isPaidInFull": is_paid_in_full(order)}


def refund_payment(payment, refund=None):
    """LLD RefundPayment. Internal only: called by update_order (cancel), confirm_card_payment and
    process_queued_payments."""
    if payment.payment_status != Payment.SUCCESSFUL:
        raise Conflict("Only successful payments can be refunded.", code="payment_not_successful")
    if payment.order.started_at:
        raise Conflict("Orders can't be refunded once they've started.", code="order_already_started")
    already = payment.refunds.exclude(status=Refund.DENIED).exclude(id=getattr(refund, "id", None)).aggregate(
        s=Sum("amount")
    )["s"] or Decimal("0")
    if refund is None:
        remaining = to_money(payment.amount - already)
        if remaining <= 0:
            raise Conflict("Nothing left to refund.", code="nothing_to_refund")
        refund = Refund(payment=payment, amount=remaining, status=Refund.APPROVED)
        refund.save()
    try:
        result = _send_refund(payment, refund)
    except ProviderUnavailable:
        return refund  # stays approved; process_queued_payments() retries it
    _record_refund_result(refund, result)
    return refund


_PROCESSOR_REFUND_REJECTED = ("failed", "canceled")


def _send_refund(payment, refund):
    """Ask the processor for the Refund, or how the one it already has is going.

    The Refund's id is the idempotency key, so a retry can never refund twice. Once the processor has
    rejected a try, the next try needs a new key; it is made from the rejected refund's id, so retrying
    that same try (e.g. after a timeout) still reuses one key.
    """
    provider = get_payment_provider()
    key = str(refund.id)
    if refund.processor_refund_id:
        result = provider.retrieve_refund(refund.processor_refund_id)
        if result.status not in _PROCESSOR_REFUND_REJECTED:
            return result
        key = f"{refund.id}:{refund.processor_refund_id}"
    return provider.create_refund(
        intent_id=payment.processor_payment_id, amount_cents=to_cents(refund.amount), idempotency_key=key
    )


def _record_refund_result(refund, result):
    """Completes the Refund once the processor says it succeeded. Pending or rejected: stays approved."""
    refund.processor_refund_id = result.id
    if result.status == "succeeded":
        refund.status, refund.completed_at = Refund.COMPLETED, timezone.now()
    elif refund.status == Refund.REQUESTED:
        refund.status = Refund.APPROVED
    refund.save(update_fields=["status", "completed_at", "processor_refund_id"])
    if refund.status == Refund.COMPLETED:
        events.order_updated(refund.payment.order, f"Refunded ${refund.amount}")


def confirm_processor_refund(processor_refund_id):
    """LLD RefundPayment step 3, "when Stripe confirms it": completes an approved Refund the processor
    reported as pending. Called from the processor's refund webhook. Like confirm_card_payment, it reads
    the status back from the processor and never trusts the webhook's. A rejected refund stays approved
    for process_queued_payments() to try again."""
    with transaction.atomic():
        refund = (
            Refund.objects.select_for_update()
            .select_related("payment__order")
            .filter(processor_refund_id=processor_refund_id)
            .first()
        )
        if refund is None:
            raise NotFound("Refund not found.", code="refund_not_found")
        if refund.status != Refund.APPROVED:
            return refund
        result = get_payment_provider().retrieve_refund(processor_refund_id)
        if result.status == "succeeded":
            _record_refund_result(refund, result)
        return refund


def process_queued_payments(store_id, now=None):
    """LLD ProcessQueuedPayments, for one store's payments and refunds.

    Each payment and refund is handled on its own: one that fails is logged and left for the next run.
    """
    now = now or timezone.now()
    result = {"paymentsStarted": 0, "paymentsConfirmed": 0, "refundsCompleted": 0, "refundsFailing": []}

    queued = Payment.objects.filter(order__store_id=store_id, payment_status=Payment.QUEUED)
    for payment_id in queued.order_by("created_at").values_list("id", flat=True):
        try:
            if _start_queued_payment(payment_id, now):
                result["paymentsStarted"] += 1
        except Exception:  # LLD: no errors; tried again on the next run
            logger.exception("Queued payment %s could not be started", payment_id)

    stale = Payment.objects.filter(
        order__store_id=store_id,
        payment_status=Payment.PENDING,
        processor_payment_id__isnull=False,
        created_at__lte=now - config.PENDING_PAYMENT_CHECK_AFTER,
    )
    for processor_id in stale.order_by("created_at").values_list("processor_payment_id", flat=True):
        try:
            if confirm_card_payment(processor_id)["payment"].payment_status != Payment.PENDING:
                result["paymentsConfirmed"] += 1
        except Exception:  # a mismatch is already marked failed and audited
            logger.exception("Pending payment %s could not be checked", processor_id)

    approved = Refund.objects.filter(payment__order__store_id=store_id, status=Refund.APPROVED)
    for refund_id in approved.order_by("created_at").values_list("id", flat=True):
        try:
            completed = _retry_refund(refund_id, now)
        except Exception:
            logger.exception("Refund %s could not be retried", refund_id)
            completed = False
        if completed:
            result["refundsCompleted"] += 1
        elif _refund_failing_too_long(refund_id, now):
            result["refundsFailing"].append(refund_id)
    return result


def _start_queued_payment(payment_id, now):
    """ProcessQueuedPayments step 1: create the PaymentIntent the store couldn't create while offline."""
    with transaction.atomic():
        order_id = Payment.objects.filter(id=payment_id).values_list("order_id", flat=True).first()
        order = Order.objects.select_for_update().get(id=order_id)  # order before payment, as in a cancel
        payment = Payment.objects.select_for_update().get(id=payment_id)
        if payment.payment_status != Payment.QUEUED:
            return False
        if order.started_at or order.status == OrderStatus.CANCELED:
            # Nothing was charged and the order doesn't need it any more.
            payment.payment_status = Payment.FAILED
            payment.save(update_fields=["payment_status"])
            return False
        _start_queued_intent(order, payment, now)
        events.order_updated(order, "Payments are working again. Open the app to finish paying for your order.")
    return True


def _start_queued_intent(order, payment, now):
    """Create the PaymentIntent for a queued payment and make it pending. Raises ProviderUnavailable if the
    processor still can't be reached (the payment stays queued)."""
    intent = get_payment_provider().create_intent(
        amount_cents=to_cents(payment.amount),
        currency=settings.PAYMENT_CURRENCY,
        metadata={"order_id": str(order.id), "store_id": str(order.store_id), "payment_id": str(payment.id)},
        idempotency_key=str(payment.id),
    )
    # created_at restarts so the customer has the full PENDING_PAYMENT_CHECK_AFTER to pay.
    payment.processor_payment_id, payment.payment_status, payment.created_at = intent.id, Payment.PENDING, now
    payment.save(update_fields=["processor_payment_id", "payment_status", "created_at"])
    return intent


def _refund_retry_key(refund_id):
    return f"orders:refund-retry:{refund_id}"


def _retry_refund(refund_id, now):
    """ProcessQueuedPayments step 3: RefundPayment again, waiting longer after each try that doesn't complete.

    The wait is kept in the cache. Losing it only means an earlier retry, which the idempotency key makes safe.
    Returns True when the refund is now completed.
    """
    tries, next_try = cache.get(_refund_retry_key(refund_id), (0, None))
    if next_try is not None and now < next_try:
        return False
    with transaction.atomic():
        order_id = Refund.objects.filter(id=refund_id).values_list("payment__order_id", flat=True).first()
        Order.objects.select_for_update().filter(id=order_id).first()  # order first, as in a cancel
        refund = Refund.objects.select_for_update().select_related("payment__order").get(id=refund_id)
        if refund.status == Refund.APPROVED:
            refund = refund_payment(refund.payment, refund)
    if refund.status == Refund.COMPLETED:
        cache.delete(_refund_retry_key(refund_id))
        return True
    wait = min(config.REFUND_RETRY_FIRST_WAIT * 2**tries, config.REFUND_RETRY_MAX_WAIT)
    cache.set(_refund_retry_key(refund_id), (tries + 1, now + wait), timeout=None)
    return False


def _refund_failing_too_long(refund_id, now):
    """After REFUND_FAILING_ALERT_AFTER, tell the store's managers and write an AuditLog entry, once."""
    from common.models import AuditLog

    refund = Refund.objects.select_related("payment__order__store").get(id=refund_id)
    if refund.status != Refund.APPROVED or now - refund.created_at < config.REFUND_FAILING_ALERT_AFTER:
        return False
    if not AuditLog.objects.filter(action="refund_failing", entity_id=refund.id).exists():
        order = refund.payment.order
        events.audit(None, "refund_failing", refund, {"amount": str(refund.amount)}, store=order.store)
        _notify_managers(
            order.store,
            order,
            f"A ${refund.amount} refund for order {order.pickup_code} has failed for a day. "
            "Please refund it by hand in the payment processor's dashboard.",
        )
    return True


def simulate_fake_payment(processor_payment_id, outcome):
    """Development only: play the customer on the fake checkout screen, then confirm."""
    from common.providers.payments import FakePaymentProvider

    if settings.PAYMENT_PROVIDER != "fake":
        raise NotFound("Not available.")
    if outcome not in ("succeed", "decline", "processing"):
        raise InvalidInput("Outcome must be succeed, decline, or processing.", code="outcome_invalid")
    if not Payment.objects.filter(processor_payment_id=processor_payment_id).exists():
        raise NotFound("Payment not found.", code="payment_not_found")
    FakePaymentProvider.simulate_customer_action(processor_payment_id, outcome)
    return confirm_card_payment(processor_payment_id)


# ---------------------------------------------------------------------------
# Payment service: revenue and store expenses
# ---------------------------------------------------------------------------


def _local_date(store, at) -> date:
    return at.astimezone(ZoneInfo(store.time_zone)).date()


def _day_bounds(store, day):
    """The UTC start and end of a store-local date."""
    tz = ZoneInfo(store.time_zone)
    start = datetime.combine(day, time.min, tzinfo=tz)
    return start, datetime.combine(day + timedelta(days=1), time.min, tzinfo=tz)


def _staff_store(caller, store_id):
    """The store, if the caller is a manager or admin for it or a super_admin (LLD revenue and dashboard
    Permissions). Out-of-scope stores are "not found"."""
    if caller is None or getattr(caller, "role", None) not in roles.ORDER_STAFF_ROLES:
        raise NotPermitted("Only a store's managers and admins can see this.")
    store = Store.objects.filter(id=store_id).first()
    if store is None or not is_staff_for_store(caller, store.id):
        raise NotFound("Store not found.", code="store_not_found")
    return store


def _date_range(start_date, end_date, max_days):
    if start_date > end_date:
        raise InvalidInput("The start date must be on or before the end date.", code="date_range_invalid")
    if (end_date - start_date).days >= max_days:
        raise InvalidInput(f"Choose a range of at most {max_days} days.", code="date_range_invalid")


def _pre_tax(amount, order):
    """LLD CalculateDailyRevenue step 4: revenue counts only the pre-tax share of a payment or refund."""
    if not order.total_price:
        return Decimal("0")
    return amount * (order.total_price - order.tax_amount) / order.total_price


def _revenue_totals(store, day):
    """Gross, refunds, and expenses for a store-local day (LLD CalculateDailyRevenue steps 2-5)."""
    start, end = _day_bounds(store, day)
    payments = Payment.objects.filter(
        order__store=store,
        payment_method=Payment.CARD,
        payment_status=Payment.SUCCESSFUL,
        created_at__gte=start,
        created_at__lt=end,
    ).select_related("order")
    refunds = Refund.objects.filter(
        payment__order__store=store,
        payment__payment_method=Payment.CARD,
        status=Refund.COMPLETED,
        completed_at__gte=start,
        completed_at__lt=end,
    ).select_related("payment__order")
    expenses = StoreExpense.objects.filter(store=store, date=day).aggregate(s=Sum("amount"))["s"] or Decimal("0")
    return {
        "grossAmount": to_money(sum((_pre_tax(p.amount, p.order) for p in payments), Decimal("0"))),
        "refundAmount": to_money(sum((_pre_tax(r.amount, r.payment.order) for r in refunds), Decimal("0"))),
        "expenseAmount": to_money(expenses),
    }


def _with_net(totals):
    return {**totals, "netAmount": totals["grossAmount"] - totals["refundAmount"] - totals["expenseAmount"]}


def calculate_daily_revenue(store_id, day, now=None):
    """LLD CalculateDailyRevenue. Store node only; not exposed to the app. Creates or replaces the day's row.

    Runs nightly (close_out_revenue), after AddStoreExpense for that day, and after a late payment or
    refund arrives through sync (rerun_revenue_after_sync).
    """
    now = now or timezone.now()
    store = Store.objects.filter(id=store_id).first()
    if store is None:
        raise NotFound("Store not found.", code="store_not_found")
    if day > _local_date(store, now):
        raise InvalidInput("Revenue can't be calculated for a future day.", code="date_in_future")
    totals = _revenue_totals(store, day)
    with transaction.atomic():
        row = Revenue.objects.select_for_update().filter(store=store, date=day).first() or Revenue(
            store=store, date=day
        )
        row.gross_amount, row.refund_amount, row.expense_amount = (
            totals["grossAmount"],
            totals["refundAmount"],
            totals["expenseAmount"],
        )
        row.created_at = now
        row.save()
    row.refresh_from_db(fields=["net_amount"])
    return {"storeId": store.id, "date": day, **totals, "netAmount": row.net_amount, "createdAt": row.created_at}


def close_out_revenue(store_id, now=None):
    """Nightly part of CalculateDailyRevenue: once the store has closed for the day, saves that day's row.

    Run every 30 minutes by orders/tasks.py; a day that already has a row is left alone, and a missed run
    is caught up the next day.
    """
    now = now or timezone.now()
    store = Store.objects.filter(id=store_id).prefetch_related("hours").first()
    if store is None:
        return []
    today = _local_date(store, now)
    days = [today - timedelta(days=1)]
    reopens = next_opening(store, now)
    if not is_open_at(store, now) and (reopens is None or _local_date(store, reopens) > today):
        days.append(today)  # closed for the rest of today
    have = set(Revenue.objects.filter(store=store, date__in=days).values_list("date", flat=True))
    return [calculate_daily_revenue(store.id, day, now=now) for day in days if day not in have]


def rerun_revenue_after_sync(store_id, at, changed_at, *, order_id=None, payment_id=None, now=None):
    """CalculateDailyRevenue step 1, the late part: a card payment (`order_id`) or a completed refund
    (`payment_id`) made at `at` reached this store's node through sync at `changed_at`, so its day is
    calculated again. Called by orders/signals.py through a task, after the sync batch is saved.

    Returns the new Revenue row, or None when nothing needed doing:
      - the order belongs to another store (this node only holds a backup copy of it)
      - the day is today and has no row yet: the nightly close-out will count it
      - the day's row was calculated after the change was saved, so it already counts it. Many changes
        in one batch queue many reruns; only the first one does any work.
    """
    now = now or timezone.now()  # before the totals are read, so a row's createdAt never hides a change
    orders = Order.objects.filter(store_id=store_id).select_related("store")
    order = (orders.filter(id=order_id) if order_id else orders.filter(payments__id=payment_id)).first()
    if order is None:
        return None
    store = order.store
    day, today = _local_date(store, at), _local_date(store, now)
    row = Revenue.objects.filter(store=store, date=day).first()
    if day > today or (day == today and row is None):
        return None
    if row is not None and row.created_at > changed_at:
        return None
    return calculate_daily_revenue(store.id, day, now=now)


def add_store_expense(caller, store_id, *, category, amount, description, date, now=None):
    """LLD AddStoreExpense. Other modules recording spending for a store pass STORE_SYSTEM as the caller."""
    now = now or timezone.now()
    if caller is STORE_SYSTEM:
        store = Store.objects.filter(id=store_id).first()
        if store is None:
            raise NotFound("Store not found.", code="store_not_found")
    else:
        store = _staff_store(caller, store_id)
    if category not in StoreExpense.CATEGORIES:
        raise InvalidInput("Category must be supplies, repair, or other.", code="category_invalid")
    amount = to_money(amount)
    if amount == 0:
        raise InvalidInput("The amount can't be 0.", code="amount_zero")
    if abs(amount) >= Decimal("100000000"):
        raise InvalidInput("That amount is too large.", code="amount_invalid")
    description = (description or "").strip()
    if not 1 <= len(description) <= 200:
        raise InvalidInput("Describe the expense in 1 to 200 characters.", code="description_invalid")
    if date > _local_date(store, now):
        raise InvalidInput("An expense can't be dated in the future.", code="date_in_future")
    with transaction.atomic():
        expense = StoreExpense(store=store, category=category, amount=amount, description=description, date=date)
        expense.save()
        events.audit(
            None if caller is STORE_SYSTEM else caller,
            "add_store_expense",
            expense,
            {"amount": str(amount), "category": category},
        )
        if date < _local_date(store, now):
            calculate_daily_revenue(store.id, date, now=now)
    return expense_to_dict(expense)


def expense_to_dict(expense):
    return {
        "id": expense.id,
        "storeId": expense.store_id,
        "category": expense.category,
        "amount": expense.amount,
        "description": expense.description,
        "date": expense.date,
    }


def get_store_expenses(caller, store_id, start_date, end_date, category=None):
    """LLD GetStoreExpenses."""
    store = _staff_store(caller, store_id)
    _date_range(start_date, end_date, config.REPORT_MAX_DAYS)
    if category is not None and category not in StoreExpense.CATEGORIES:
        raise InvalidInput("Category must be supplies, repair, or other.", code="category_invalid")
    expenses = StoreExpense.objects.filter(store=store, date__gte=start_date, date__lte=end_date)
    if category:
        expenses = expenses.filter(category=category)
    expenses = list(expenses.order_by("-date", "-created_at"))
    by_category = {c: Decimal("0.00") for c in StoreExpense.CATEGORIES}
    for e in expenses:
        by_category[e.category] += e.amount
    return {
        "expenses": [expense_to_dict(e) for e in expenses],
        "totalsByCategory": by_category,
        "total": sum(by_category.values(), Decimal("0.00")),
    }


def _period_start(day, group_by):
    if group_by == "week":
        return day - timedelta(days=day.weekday())  # weeks start on Monday
    if group_by == "month":
        return day.replace(day=1)
    return day


def _store_daily_totals(store, start_date, end_date, now):
    """{date: totals} for one store; today (no row yet) is calculated live without saving."""
    rows = Revenue.objects.filter(store=store, date__gte=start_date, date__lte=end_date)
    daily = {
        r.date: {"grossAmount": r.gross_amount, "refundAmount": r.refund_amount, "expenseAmount": r.expense_amount}
        for r in rows
    }
    today = _local_date(store, now)
    if start_date <= today <= end_date:
        daily[today] = _revenue_totals(store, today)
    return daily


def _add(totals, more):
    for key in ("grossAmount", "refundAmount", "expenseAmount"):
        totals[key] += more[key]


def _zero_totals():
    return {"grossAmount": Decimal("0.00"), "refundAmount": Decimal("0.00"), "expenseAmount": Decimal("0.00")}


def get_revenue_report(caller, start_date, end_date, store_id=None, group_by="day", now=None):
    """LLD GetRevenueReport. Without `store_id`: the caller's stores, or every store for a super_admin."""
    now = now or timezone.now()
    if group_by not in ("day", "week", "month"):
        raise InvalidInput("Group by day, week, or month.", code="group_by_invalid")
    _date_range(start_date, end_date, config.REPORT_MAX_DAYS)
    if store_id is not None:
        stores = [_staff_store(caller, store_id)]
    else:
        stores = _staff_stores(caller)
    days = (end_date - start_date).days + 1
    prev_start, prev_end = start_date - timedelta(days=days), start_date - timedelta(days=1)

    periods, total, previous, per_store = {}, _zero_totals(), _zero_totals(), []
    for store in stores:
        store_total = _zero_totals()
        for day, totals in _store_daily_totals(store, start_date, end_date, now).items():
            _add(periods.setdefault(_period_start(day, group_by), _zero_totals()), totals)
            _add(store_total, totals)
        _add(total, store_total)
        for totals in _store_daily_totals(store, prev_start, prev_end, now).values():
            _add(previous, totals)
        per_store.append({"storeId": store.id, "storeName": store.name, **_with_net(store_total)})

    total, previous = _with_net(total), _with_net(previous)
    return {
        "groupBy": group_by,
        "periods": [{"startDate": start, **_with_net(periods[start])} for start in sorted(periods)],
        "total": total,
        "previousPeriod": {"startDate": prev_start, "endDate": prev_end, **previous},
        "change": {key: total[key] - previous[key] for key in total},
        "stores": per_store if len(stores) > 1 else None,
    }


def _staff_stores(caller):
    """Every store a manager or admin covers, or every active store for a super_admin."""
    if caller is None or getattr(caller, "role", None) not in roles.ORDER_STAFF_ROLES:
        raise NotPermitted("Only a store's managers and admins can see this.")
    scope = stores_for(caller)
    stores = Store.objects.filter(is_active=True) if scope is None else Store.objects.filter(id__in=scope)
    return list(stores.order_by("name"))


# ---------------------------------------------------------------------------
# Order service: the store's order queue (manager dashboard)
# ---------------------------------------------------------------------------


def _payment_summary(order):
    """isPaidInFull and amountOwed from prefetched payments and refunds (no extra queries per order)."""
    payments = list(order.payments.all())
    paid = sum((p.amount for p in payments if p.payment_status == Payment.SUCCESSFUL), Decimal("0"))
    started = sum(
        (p.amount for p in payments if p.payment_status in (Payment.SUCCESSFUL, Payment.PENDING, Payment.QUEUED)),
        Decimal("0"),
    )
    refunded = sum((r.amount for p in payments for r in p.refunds.all() if r.status == Refund.COMPLETED), Decimal("0"))
    return {
        "isPaidInFull": order.total_price == 0 or paid - refunded >= order.total_price,
        "amountOwed": max(to_money(order.total_price - started + refunded), Decimal("0.00")),
        # Payments the customer started but hasn't finished (pending at the processor, or queued).
        "amountInProgress": to_money(started - paid),
    }


def _store_order_to_dict(order):
    on_hold = any(
        r.status in (Refund.REQUESTED, Refund.APPROVED) for p in order.payments.all() for r in p.refunds.all()
    )
    return {
        "id": order.id,
        "status": order.status,
        "startMethod": order.start_method,
        "scheduledReadyTime": order.scheduled_ready_time,
        "taxAmount": order.tax_amount,
        "totalPrice": order.total_price,
        "originalOrderId": order.original_order_id,
        "coolerId": order.cooler_id,
        "coolerNumber": order.cooler.cooler_number if order.cooler_id else None,
        "createdAt": order.created_at,
        "startedAt": order.started_at,
        "readyAt": order.ready_at,
        "pickedUpAt": order.picked_up_at,
        "isOnHold": on_hold,
        "username": order.user.username if order.user_id else None,
        "items": [{"drinkName": i.drink.name, "quantity": i.quantity} for i in order.items.all()],
        "payment": _payment_summary(order),
    }


def _cooler_to_dict(cooler, now):
    return {
        "id": cooler.id,
        "coolerNumber": cooler.cooler_number,
        "status": cooler.status,
        "currentOrderId": cooler.current_order_id,
        "occupiedSince": cooler.occupied_since,
        "waitingMinutes": int((now - cooler.occupied_since).total_seconds() // 60) if cooler.occupied_since else None,
    }


def get_store_orders(
    caller, store_id, *, statuses=None, start_date=None, end_date=None, before=None, limit=50, now=None
):
    """LLD GetStoreOrders. Also returns the store's active coolers, so the dashboard can draw the cooler grid
    with each drink's waiting time (Requirements: Manager Dashboard); no LLD function lists coolers."""
    now = now or timezone.now()
    if caller is STORE_SYSTEM:
        store = Store.objects.filter(id=store_id).first()
        if store is None:
            raise NotFound("Store not found.", code="store_not_found")
    else:
        store = _staff_store(caller, store_id)
    if statuses is not None:
        bad = [s for s in statuses if s not in OrderStatus.ALL]
        if bad or not statuses:
            raise InvalidInput("Choose statuses from the order status list.", code="status_invalid")
    if not 1 <= int(limit) <= config.STORE_ORDERS_MAX_LIMIT:
        raise InvalidInput(f"Limit must be between 1 and {config.STORE_ORDERS_MAX_LIMIT}.", code="limit_invalid")
    if (start_date is None) != (end_date is None):
        raise InvalidInput("Send both a start and an end date, or neither.", code="date_range_invalid")

    statuses = statuses or OrderStatus.ACTIVE
    orders = Order.objects.filter(store=store, status__in=statuses)
    if start_date is not None:
        _date_range(start_date, end_date, config.REPORT_MAX_DAYS)
        orders = orders.filter(
            created_at__gte=_day_bounds(store, start_date)[0], created_at__lt=_day_bounds(store, end_date)[1]
        )
    if before is not None:
        orders = orders.filter(created_at__lt=before)
    # The queue (only active statuses) shows the most urgent first; history is newest first.
    if set(statuses) <= set(OrderStatus.ACTIVE):
        orders = orders.order_by(Coalesce("scheduled_ready_time", "created_at"), "created_at")
    else:
        orders = orders.order_by("-created_at")
    orders = orders.select_related("user", "cooler").prefetch_related("items__drink", "payments__refunds")
    coolers = PickupCooler.objects.filter(store=store, is_active=True).order_by("cooler_number")
    return {
        "orders": [_store_order_to_dict(o) for o in orders[: int(limit)]],
        "coolers": [_cooler_to_dict(c, now) for c in coolers],
    }


# ---------------------------------------------------------------------------
# Order completion service: order statistics (manager dashboard)
# ---------------------------------------------------------------------------


def _time_stats(seconds):
    """Average, median, and 90th percentile (nearest rank) in minutes, or None without data."""
    if not seconds:
        return None
    ordered = sorted(seconds)
    p90 = ordered[math.ceil(0.9 * len(ordered)) - 1]
    return {
        "averageMinutes": round(sum(ordered) / len(ordered) / 60, 1),
        "medianMinutes": round(statistics.median(ordered) / 60, 1),
        "p90Minutes": round(p90 / 60, 1),
        "count": len(ordered),
    }


def _order_stats(orders):
    counts = Counter(o.status for o in orders)
    picked_up = counts.get(OrderStatus.PICKED_UP, 0)
    remakes = sum(1 for o in orders if o.original_order_id)
    scheduled = [o for o in orders if o.scheduled_ready_time and o.ready_at]
    make = [(o.ready_at - o.started_at).total_seconds() for o in orders if o.ready_at and o.started_at]
    wait = [(o.picked_up_at - o.ready_at).total_seconds() for o in orders if o.picked_up_at and o.ready_at]
    total = [(o.picked_up_at - o.started_at).total_seconds() for o in orders if o.picked_up_at and o.started_at]
    return {
        "orderCount": len(orders),
        "countsByStatus": {s: counts.get(s, 0) for s in OrderStatus.ALL},
        "remakeCount": remakes,
        "remakeRate": round(remakes / picked_up, 3) if picked_up else None,
        "thrownOutCount": counts.get(OrderStatus.THROWN_OUT, 0),
        "makeTime": _time_stats(make),
        "coolerWait": _time_stats(wait),
        "totalTime": _time_stats(total),
        "onTimeRate": (
            round(sum(1 for o in scheduled if o.ready_at <= o.scheduled_ready_time) / len(scheduled), 3)
            if scheduled
            else None
        ),
    }


def get_order_stats(caller, start_date, end_date, store_id=None, group_by="day"):
    """LLD GetOrderStats. Without `store_id`: the caller's stores, or every store for a super_admin.
    Days and hours are each store's local time."""
    if group_by not in ("day", "week", "month"):
        raise InvalidInput("Group by day, week, or month.", code="group_by_invalid")
    _date_range(start_date, end_date, config.STATS_MAX_DAYS)
    stores = [_staff_store(caller, store_id)] if store_id is not None else _staff_stores(caller)

    everything, periods, by_hour = [], {}, [0] * 24
    for store in stores:
        tz = ZoneInfo(store.time_zone)
        orders = Order.objects.filter(
            store=store,
            created_at__gte=_day_bounds(store, start_date)[0],
            created_at__lt=_day_bounds(store, end_date)[1],
        ).only(
            "status",
            "original_order_id",
            "scheduled_ready_time",
            "created_at",
            "started_at",
            "ready_at",
            "picked_up_at",
        )
        for order in orders:
            local = order.created_at.astimezone(tz)
            everything.append(order)
            periods.setdefault(_period_start(local.date(), group_by), []).append(order)
            by_hour[local.hour] += 1
    return {
        "groupBy": group_by,
        "periods": [{"startDate": start, **_order_stats(periods[start])} for start in sorted(periods)],
        "total": _order_stats(everything),
        "ordersByHour": [{"hour": h, "orderCount": n} for h, n in enumerate(by_hour)],
    }
