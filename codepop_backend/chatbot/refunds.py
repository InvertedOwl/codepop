"""Refund service (LLD > AI Chatbot Module > Refund service). Owned by Dev E.

    request_refund       a customer asks for their money back on an order that hasn't started
    get_refund_requests  managers and admins see the requests waiting for them
    review_refund        a manager or admin approves or denies a request

A requested Refund puts the order on hold: orders won't start it until a person reviews the request.
Approving cancels the order, and the Payment service sends the money back.
"""

from decimal import Decimal

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from catalog.services import as_uuid
from common import events
from common.errors import Conflict, InvalidInput, NotFound, NotPermitted
from notifications import services as notifications
from orders import services as orders_services
from orders.models import Order, OrderStatus, Payment, Refund
from users import roles
from users.models import Store
from users.scope import admins_for, is_staff_for_store, managers_for, stores_for

from .models import ChatMessage, SupportTicket
from .services import _caller_conversations, _check_order, message_to_dict

MAX_REASON_LENGTH = 500
MAX_NOTES_LENGTH = 500
REFUND_STATUSES = (Refund.REQUESTED, Refund.APPROVED, Refund.DENIED, Refund.COMPLETED)
REVIEW_ROLES = roles.ORDER_STAFF_ROLES  # LLD: a manager or admin for the order's store; a super_admin

STARTED_REPLY = (
    "Your order has already started, so it can't be refunded. "
    "If something is wrong with your drink, you can ask for a remake after you pick it up."
)


def clean_reason(reason) -> str:
    """The customer's reason, 1 to 500 characters (RequestRefund and RequestRemake)."""
    reason = (reason or "").strip()
    if not reason or len(reason) > MAX_REASON_LENGTH:
        raise InvalidInput(f"Tell us what happened in up to {MAX_REASON_LENGTH} characters.", code="reason_invalid")
    return reason


def ticket_for_request(caller, order, pickup_code, ticket_id, ticket_type):
    """The caller's conversation (`ticket_id`) or a new ticket, pointed at this order. Not saved yet.

    Call inside a transaction. Used by RequestRefund and RequestRemake.
    """
    if ticket_id is None:
        ticket = SupportTicket(user=caller)
    else:
        mine = _caller_conversations(caller, order.id, pickup_code)
        ticket = mine.select_for_update().filter(id=as_uuid(ticket_id)).first()
        if ticket is None:
            raise NotFound("That conversation was not found.", code="ticket_not_found")
        if ticket.status == SupportTicket.RESOLVED:
            raise Conflict(
                "This conversation is closed. Start a new one if you still need help.", code="ticket_resolved"
            )
    ticket.type, ticket.order_id, ticket.store = ticket_type, order.id, order.store
    return ticket


def tell_store_staff(order, message):
    """A Notification to the managers and admins for the order's store, if it has any."""
    recipients = list(managers_for(order.store)) + list(admins_for(order.store))
    if recipients:
        notifications.notify(recipients, notifications.OTHER, message, store=order.store, order=order)


def _left_to_refund(payment) -> Decimal:
    """The payment's amount minus every refund that wasn't denied."""
    taken = payment.refunds.exclude(status=Refund.DENIED).aggregate(s=Sum("amount"))["s"] or Decimal("0")
    return payment.amount - taken


def _refund_to_dict(refund, *, for_staff=False):
    data = {"id": refund.id, "paymentId": refund.payment_id, "amount": refund.amount, "status": refund.status}
    if for_staff:
        data["paymentMethod"] = refund.payment.payment_method
        data["createdAt"] = refund.created_at
    return data


def request_refund(caller, order_id, reason, *, pickup_code=None, ticket_id=None):
    """LLD RequestRefund. For the user who placed the order, or a guest with its pickup code.

    Returns {"result": "requested", ticketId, refunds, totalRequested}, or
    {"result": "remake_offered", orderStatus} when the drinks are already being made.
    """
    reason = clean_reason(reason)
    _check_order(caller, order_id, pickup_code)  # NotFound unless the caller placed the order

    with transaction.atomic():
        order = Order.objects.select_for_update(of=("self",)).select_related("store").get(id=as_uuid(order_id))
        if order.status == OrderStatus.CANCELED:
            raise Conflict("This order was already canceled.", code="order_canceled")
        if order.status in (OrderStatus.PICKED_UP, OrderStatus.THROWN_OUT):
            raise Conflict(
                "This order is finished, so it can't be refunded. You can ask for a remake instead.",
                code="order_finished",
            )
        if order.started_at is not None or order.status in OrderStatus.STARTED:
            return {"result": "remake_offered", "orderStatus": order.status}
        if order.total_price == 0:
            raise Conflict("This order was a free remake, so there is nothing to refund.", code="free_remake")

        paid = order.payments.select_for_update().filter(payment_status=Payment.SUCCESSFUL).order_by("created_at")
        if not paid:
            raise Conflict(
                "Nothing has been charged for this order yet. Cancel the order instead.", code="no_successful_payment"
            )
        if Refund.objects.filter(payment__order=order, status=Refund.REQUESTED).exists():
            raise Conflict("A refund for this order is already waiting for review.", code="refund_already_requested")
        # Always the full amount that's left: none of the drinks have been made.
        amounts = [(payment, _left_to_refund(payment)) for payment in paid]
        amounts = [(payment, amount) for payment, amount in amounts if amount > 0]
        if not amounts:
            raise Conflict("This order has already been refunded.", code="nothing_to_refund")

        ticket = ticket_for_request(caller, order, pickup_code, ticket_id, SupportTicket.REFUND_REQUEST)
        ticket.status = SupportTicket.ESCALATED  # a person has to review it
        ticket.save()
        ChatMessage(ticket=ticket, sender=ChatMessage.USER, message=reason).save()
        refunds = []
        for payment, amount in amounts:
            refund = Refund(payment=payment, support_ticket_id=ticket.id, amount=amount, status=Refund.REQUESTED)
            refund.save()
            refunds.append(refund)

        tell_store_staff(
            order, f"A refund request for order {order.pickup_code} is waiting for review. See Refund requests."
        )
        events.order_updated(order, "Your refund request was sent. Your order is on hold until the store reviews it.")

    return {
        "result": "requested",
        "ticketId": ticket.id,
        "refunds": [_refund_to_dict(r) for r in refunds],
        "totalRequested": sum((r.amount for r in refunds), Decimal("0")),
    }


def _require_review_staff(caller):
    if caller is None or caller.role not in REVIEW_ROLES:
        raise NotPermitted("Only a store's managers and admins can review refunds.")


def get_refund_requests(caller, *, store_id=None, status=Refund.REQUESTED):
    """LLD GetRefundRequests. One entry per order, oldest request first.

    `status` is requested (default), approved, denied, completed, or all.
    Card details and the customer's email are never returned.
    """
    _require_review_staff(caller)
    if status != "all" and status not in REFUND_STATUSES:
        raise InvalidInput(f"{status!r} is not a refund status.", code="status_invalid")

    refunds = Refund.objects.select_related("payment__order")
    scope = stores_for(caller)
    if scope is not None:
        refunds = refunds.filter(payment__order__store_id__in=scope)
    if store_id is not None:
        store = Store.objects.filter(id=as_uuid(store_id)).first()
        if store is None:
            raise NotFound("That store was not found.", code="store_not_found")
        if not is_staff_for_store(caller, store.id):
            raise NotPermitted("You can only see refunds for the stores you work with.")
        refunds = refunds.filter(payment__order__store=store)
    if status != "all":
        refunds = refunds.filter(status=status)

    by_order = {}
    for refund in refunds.order_by("created_at", "id"):
        by_order.setdefault(refund.payment.order_id, []).append(refund)

    ticket_ids = {r.support_ticket_id for group in by_order.values() for r in group if r.support_ticket_id}
    tickets = {t.id: t for t in SupportTicket.objects.filter(id__in=ticket_ids)}
    messages = {}
    for message in ChatMessage.objects.filter(ticket_id__in=ticket_ids).order_by("created_at", "version"):
        messages.setdefault(message.ticket_id, []).append(message)

    requests = []
    for group in by_order.values():  # already oldest first
        order = group[0].payment.order
        ticket = tickets.get(group[0].support_ticket_id)
        requests.append(
            {
                "order": {
                    "id": order.id,
                    "storeId": order.store_id,
                    "pickupCode": order.pickup_code,
                    "status": order.status,
                    "scheduledReadyTime": order.scheduled_ready_time,
                    "totalPrice": order.total_price,
                    "createdAt": order.created_at,
                },
                "refunds": [_refund_to_dict(r, for_staff=True) for r in group],
                "totalRequested": sum((r.amount for r in group), Decimal("0")),
                "ticket": _ticket_for_staff(ticket, messages.get(ticket.id, []), group[0]) if ticket else None,
            }
        )
    return requests


def _ticket_for_staff(ticket, messages, first_refund):
    """The ticket with its messages. The reason is what the customer wrote when they asked for the refund."""
    from_user = [m for m in messages if m.sender == ChatMessage.USER]
    at_request = [m for m in from_user if m.created_at <= first_refund.created_at]
    reason = (at_request or from_user or [None])[-1]
    return {
        "id": ticket.id,
        "status": ticket.status,
        "reason": reason.message if reason else None,
        "messages": [message_to_dict(m) for m in messages],
    }


def review_refund(caller, order_id, approve, notes=None):
    """LLD ReviewRefund. Approving cancels the order and refunds it; denying lets the order go ahead.

    `notes` is sent to the customer in the ticket. It is required when denying.
    If the order has already started, the request is denied automatically and Conflict is raised.
    """
    _require_review_staff(caller)
    notes = (notes or "").strip() or None
    if notes and len(notes) > MAX_NOTES_LENGTH:
        raise InvalidInput(f"Notes can be at most {MAX_NOTES_LENGTH} characters.", code="notes_too_long")
    if not approve and not notes:
        raise InvalidInput("Tell the customer why the refund was not approved.", code="notes_required")

    with transaction.atomic():
        # The order row is locked so it can't start while it is being reviewed.
        order = Order.objects.select_for_update(of=("self",)).select_related("store").filter(id=as_uuid(order_id))
        order = order.first()
        if order is None or not is_staff_for_store(caller, order.store_id):
            raise NotFound("Order not found.", code="order_not_found")
        waiting = Refund.objects.select_for_update(of=("self",)).select_related("payment")
        refunds = list(waiting.filter(payment__order=order, status=Refund.REQUESTED).order_by("created_at", "id"))
        if not refunds:
            raise Conflict("This order has no refund waiting for review.", code="no_refund_waiting")

        too_late = bool(approve) and order.started_at is not None
        approved = bool(approve) and not too_late
        for refund in refunds:
            refund.status = Refund.APPROVED if approved else Refund.DENIED
            refund.save(update_fields=["status"])
        if approved:
            # Canceling sends the money back through the Payment service, using these approved Refund rows.
            orders_services.update_order(caller, order.id, status=OrderStatus.CANCELED)
            order.refresh_from_db()
            for refund in refunds:
                refund.refresh_from_db()

        ticket = _close_ticket(refunds[0].support_ticket_id, caller, notes, automatic=too_late)
        total = sum((r.amount for r in refunds), Decimal("0"))
        for refund in refunds:
            events.audit(
                caller,
                "refund approved" if approved else "refund denied",
                refund,
                {"amount": str(refund.amount), "orderId": str(order.id), "automatic": too_late},
                store=order.store,
            )
        if approved:
            events.order_updated(order, f"Your refund of ${total} was approved and your order was canceled.")
        elif too_late:
            events.order_updated(order, STARTED_REPLY)
        else:
            events.order_updated(
                order, "Your refund request was not approved, so your order will go ahead. Open the chat for details."
            )

    if too_late:
        raise Conflict(
            "This order has already started, so the request was denied. "
            "The customer was told they can ask for a remake.",
            code="order_already_started",
        )
    return {
        "refunds": [_refund_to_dict(r) for r in refunds],
        "orderStatus": order.status,
        "ticketId": ticket.id if ticket else None,
    }


def _close_ticket(ticket_id, caller, notes, *, automatic):
    """Resolve the refund's ticket. `automatic` means no person decided, so nobody is recorded as resolving it."""
    ticket = SupportTicket.objects.select_for_update().filter(id=ticket_id).first() if ticket_id else None
    if ticket is None or ticket.status == SupportTicket.RESOLVED:
        return ticket
    if automatic:
        ChatMessage(ticket=ticket, sender=ChatMessage.AI, message=STARTED_REPLY).save()
    elif notes:
        ChatMessage(ticket=ticket, sender=ChatMessage.STAFF, sender_user=caller, message=notes).save()
    ticket.status = SupportTicket.RESOLVED
    ticket.resolved_at = timezone.now()
    ticket.resolved_by = None if automatic else caller
    ticket.save(update_fields=["status", "resolved_at", "resolved_by"])
    return ticket
