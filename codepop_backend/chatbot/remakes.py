"""Remake service (LLD > AI Chatbot Module > Remake service). Owned by Dev E.

    request_remake  a customer's picked-up order is made again for free at the same store

The free order itself is created by orders (CreateOrder with the original order's id).
"""

from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from catalog.services import as_uuid
from common import events
from common.errors import Conflict, InvalidInput
from orders import services as orders_services
from orders.models import Order, OrderStatus, StartMethod
from users import roles
from users.scope import is_staff_for_store

from .models import ChatMessage, SupportTicket
from .refunds import clean_reason, tell_store_staff, ticket_for_request

REMAKE_WINDOW = timedelta(hours=24)  # LLD: a starting value to be tuned


def _why_not(order, now):
    """(error code, message, pass to a person?) when the order can't be remade, else None."""
    if order.status == OrderStatus.CANCELED:
        return "order_canceled", "This order was canceled, so there is nothing to remake.", False
    if order.status != OrderStatus.PICKED_UP:
        return "not_picked_up", "A remake is for an order you have already picked up.", False
    if order.original_order_id is not None:
        return "is_a_remake", "This order is already a remake, so it can't be remade again.", True
    if order.remakes.exists():
        return "already_remade", "This order was already remade.", True
    if now - order.picked_up_at > REMAKE_WINDOW:
        return "remake_window_passed", "Remakes are for orders picked up in the last 24 hours.", True
    return None


def request_remake(
    caller,
    order_id,
    reason,
    *,
    order_item_ids=None,
    start_method=StartMethod.START_BUTTON,
    scheduled_ready_time=None,
    pickup_code=None,
    ticket_id=None,
    now=None,
):
    """LLD RequestRemake. For the user who placed the order, a guest with its pickup code, or the store's staff.

    Returns {"result": "created", order, estimatedReadyTime, estimatedSecondsAfterStart, ticketId}, or
    {"result": "refund_offered", orderStatus} when the order hasn't started yet.
    A remake that isn't allowed is passed to a person (escalated ticket) and Conflict is raised.
    """
    now = now or timezone.now()
    reason = clean_reason(reason)
    orders_services.get_order_info(caller, order_id, pickup_code)  # NotFound unless the caller may see the order

    with transaction.atomic():
        order = Order.objects.select_for_update(of=("self",)).select_related("store", "user").get(id=as_uuid(order_id))
        if order.started_at is None and order.status in (OrderStatus.SCHEDULED, OrderStatus.WAITING_TO_START):
            return {"result": "refund_offered", "orderStatus": order.status}
        # Store staff asking for a customer, not for an order of their own.
        by_staff = (
            caller is not None
            and caller.id != order.user_id
            and caller.role in roles.ORDER_STAFF_ROLES
            and is_staff_for_store(caller, order.store_id)
        )

        refused = _why_not(order, now)
        if refused is None:
            items = _items_to_remake(order, order_item_ids)
            owner = order.user
            if start_method == StartMethod.GEOLOCATION and owner is not None and not owner.location_opt_in:
                raise InvalidInput(
                    "Turn on location in your settings to start orders automatically.", code="location_off"
                )
            # Orders checks the store is open and has stock, and makes the new order free.
            remake = orders_services.create_order(
                orders_services.REMAKE_SERVICE,
                store_id=order.store_id,
                items=items,
                start_method=start_method,
                scheduled_ready_time=scheduled_ready_time,
                original_order_id=order.id,
                now=now,
            )
            ticket = _save_ticket(caller, order, pickup_code, ticket_id, reason, by_staff)
            ticket.status = SupportTicket.RESOLVED  # nobody has to act on it (LLD: resolved by the system)
            ticket.resolved_at = now
            ticket.save(update_fields=["status", "resolved_at"])
            events.audit(
                caller,
                "remake created",
                remake,
                {"originalOrderId": str(order.id), "remakeOrderId": str(remake.id)},
                store=order.store,
            )
        elif refused[2] and not by_staff:
            # Not allowed, so a person takes a look.
            ticket = _save_ticket(caller, order, pickup_code, ticket_id, reason, by_staff)
            ticket.status = SupportTicket.ESCALATED
            ticket.save(update_fields=["status"])
            tell_store_staff(
                order, f"A remake request for order {order.pickup_code} needs a person. See Complaints to reply."
            )

    if refused is not None:
        code, message, passed_on = refused
        if passed_on and not by_staff:
            message += " We've asked the store's staff to take a look."
        raise Conflict(message, code=code)

    scheduled = start_method == StartMethod.SCHEDULED_TIME
    make_time = None if scheduled else orders_services.estimated_make_time(order.store_id)
    return {
        "result": "created",
        "order": orders_services.order_to_dict(remake, include_code=True),
        "estimatedReadyTime": scheduled_ready_time if scheduled else None,
        "estimatedSecondsAfterStart": None if scheduled else int(make_time.total_seconds()),
        "ticketId": ticket.id,
    }


def _items_to_remake(order, order_item_ids):
    """[(drink id, quantity)] for the chosen items, or every item. Each keeps its original quantity."""
    items = list(order.items.all())
    if order_item_ids:
        wanted = {as_uuid(item_id) for item_id in order_item_ids}
        if None in wanted or not wanted <= {item.id for item in items}:
            raise InvalidInput("One of those drinks isn't part of this order.", code="item_not_in_order")
        items = [item for item in items if item.id in wanted]
    return [(item.drink_id, item.quantity) for item in items]


def _save_ticket(caller, order, pickup_code, ticket_id, reason, by_staff):
    """The remake_request ticket with the reason in it. Staff asking for a customer open it in the customer's name."""
    ticket = ticket_for_request(caller, order, pickup_code, ticket_id, SupportTicket.REMAKE_REQUEST)
    if by_staff and ticket_id is None:
        ticket.user = order.user
    ticket.save()
    if by_staff:
        ChatMessage(ticket=ticket, sender=ChatMessage.STAFF, sender_user=caller, message=reason).save()
    else:
        ChatMessage(ticket=ticket, sender=ChatMessage.USER, message=reason).save()
    return ticket
