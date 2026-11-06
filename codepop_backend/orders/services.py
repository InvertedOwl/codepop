"""Order Management Module services (LLD > Order Management Module).

Order service:             create_order, get_order_info, update_order
Payment service:           start_card_payment, confirm_card_payment, refund_payment, amount_owed, is_paid_in_full
Order completion service:  get_nearby_stores

Guests ("general users") have no login token. They prove an order is theirs with
its pickup code, as the LLD's GetOrderInfo / StartCardPayment describe.
"""

import secrets
from collections import Counter
from decimal import Decimal

from django.conf import settings
from django.core import signing
from django.db import IntegrityError, transaction
from django.db.models import Sum
from django.utils import timezone

from catalog.models import Drink, Inventory
from catalog.services import get_active_store, load_drinks, record_inventory_change, required_ingredients
from common import events
from common.errors import Conflict, InvalidInput, NotFound, NotPermitted, ProviderUnavailable
from common.geo import haversine_miles
from common.money import to_cents, to_money
from common.providers.payments import get_payment_provider
from users import roles
from users.models import Store
from users.scope import is_staff_for_store

from . import config
from .hours import is_open_at, is_open_between, next_opening
from .models import Order, OrderItem, OrderStatus, Payment, QRCode, Refund, StartMethod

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
        if start_method == StartMethod.GEOLOCATION and caller is not None and not caller.location_opt_in:
            raise InvalidInput("Turn on location in your settings to start orders automatically.", code="location_off")

    original, owner = None, caller
    if original_order_id is not None:
        # TODO(Sprint 3): the AI Chatbot's Remake service (RequestRemake) is the other allowed caller.
        original = Order.objects.filter(id=original_order_id).first()
        if original is None:
            raise NotFound("Original order not found.", code="order_not_found")
        if (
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
    """
    qs = Order.objects.select_related("store")
    if lock:
        qs = qs.select_for_update(of=("self",))
    order = qs.filter(id=order_id).first()
    if order is None:
        raise NotFound("Order not found.", code="order_not_found")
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
    return order_to_dict(order, include_code=access in ("owner", "staff"))


def order_to_dict(order, include_code=False):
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
        },
    }
    if include_code:
        data["pickupCode"] = order.pickup_code
        qr = getattr(order, "qr_code", None)
        data["qrCodeData"] = qr.qr_code_data if qr else None
        data["coolerId"] = order.cooler_id
    return data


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
    pickup_code=None,
    now=None,
):
    """LLD UpdateOrder. Sprint 1 supports item/timing changes, starting, and canceling.

    TODO(Sprint 2): `ready` / `picked_up` / `thrown_out` with pickup coolers (CoolerID).
    """
    now = now or timezone.now()
    order, access = _find_order_for(caller, order_id, pickup_code, lock=True)
    is_customer = access == "owner"

    if add_items or remove_items or start_method or scheduled_ready_time:
        _change_items_and_timing(order, add_items, remove_items, start_method, scheduled_ready_time, now)

    if status is not None:
        if status not in OrderStatus.TRANSITIONS.get(order.status, set()):
            raise Conflict(
                f"An order that is {order.status.replace('_', ' ')} can't move to {status.replace('_', ' ')}.",
                code="status_change_not_allowed",
            )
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
            raise InvalidInput("That status change comes in a later sprint.", code="status_not_supported_yet")
        events.order_updated(order, f"Status changed to {order.status}")
    return order_to_dict(order, include_code=True)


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
        order.items.filter(drink_id__in=remove_items).delete()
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
    # TODO(Sprint 2): require an active machine that can fill orders and a free pickup cooler
    # (LLD UpdateOrder step 4, select_for_update on PickupCooler rows).
    order.status, order.started_at = OrderStatus.IN_PROGRESS, now
    order.save(update_fields=["status", "started_at"])
    for ingredient_id, amount in needed.items():
        record_inventory_change(inventory[ingredient_id], -amount, "order", order=order)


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
        events.audit(caller, "cancel_order", order.id)


# ---------------------------------------------------------------------------
# Payment service
# ---------------------------------------------------------------------------


@transaction.atomic
def start_card_payment(caller, order_id, amount=None, pickup_code=None):
    """LLD StartCardPayment. The amount always comes from the order on the server."""
    order, access = _find_order_for(caller, order_id, pickup_code, lock=True, code_may_pay_only=True)
    if order.started_at or order.status == OrderStatus.CANCELED:
        raise Conflict("This order can't be paid for anymore.", code="order_closed")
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
        # TODO(Sprint 2): ProcessQueuedPayments() in the Celery worker retries queued payments.
        return {"payment": payment, "clientSecret": None, "amountOwed": amount_owed(order), "provider": provider.name}
    payment.processor_payment_id = intent.id
    payment.save()
    return {
        "payment": payment,
        "clientSecret": intent.client_secret,
        "amountOwed": amount_owed(order),
        "provider": provider.name,
    }


@transaction.atomic
def confirm_card_payment(processor_payment_id):
    """LLD ConfirmCardPayment. Safe to call from both the app and the webhook; never trusts a status it is sent."""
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
        events.audit(None, "payment_mismatch", payment.id, {"intent": intent.id})
        raise Conflict("The payment didn't match the order.", code="payment_mismatch")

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
    """LLD RefundPayment. Internal only: called by update_order (cancel) and confirm_card_payment."""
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
        result = get_payment_provider().create_refund(
            intent_id=payment.processor_payment_id, amount_cents=to_cents(refund.amount), idempotency_key=str(refund.id)
        )
    except ProviderUnavailable:
        return refund  # stays approved; TODO(Sprint 2): ProcessQueuedPayments() retries it
    if result.status == "succeeded":
        refund.status, refund.completed_at, refund.processor_refund_id = Refund.COMPLETED, timezone.now(), result.id
        refund.save(update_fields=["status", "completed_at", "processor_refund_id"])
        events.order_updated(payment.order, f"Refunded ${refund.amount}")
    elif result.status == "pending":
        refund.processor_refund_id = result.id
        refund.status = Refund.APPROVED if refund.status == Refund.REQUESTED else refund.status
        refund.save(update_fields=["processor_refund_id", "status"])
        # TODO(Sprint 2): complete it from the processor's refund webhook (refund.updated).
    else:
        refund.status = Refund.APPROVED if refund.status == Refund.REQUESTED else refund.status
        refund.save(update_fields=["status"])
        # TODO(Sprint 2): ProcessQueuedPayments() retries refunds the processor rejected.
    return refund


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
