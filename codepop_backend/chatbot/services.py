"""AI Chatbot Module services (LLD > AI Chatbot Module). Owned by Dev F; the Refund and Remake
services go in `refunds.py` and `remakes.py` (Dev E, Sprint 3).

Contract for other apps:
    open_rating_complaint(rating, comment=None) -> ticket id   (called by RateDrink)

Customer functions: send_chat_message, get_chat_conversation (the AI Chat page).
Staff functions: get_support_tickets, resolve_support_ticket (manager dashboard Complaints panel).
"""

import logging
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from catalog.services import as_date, as_uuid
from common.errors import Conflict, InvalidInput, NotFound, NotPermitted
from common.providers.ai import get_ai_provider
from notifications import services as notifications
from notifications.queue import job_queue_reachable
from users import roles
from users.models import Store
from users.scope import admins_for, is_staff_for_store, managers_for, stores_for

from .models import TICKET_STATUSES, TICKET_TYPES, ChatMessage, SupportTicket

logger = logging.getLogger("codepop.chatbot")


def open_rating_complaint(rating, comment: str | None = None):
    """Open, reopen, or add to the complaint SupportTicket for a low rating (LLD RateDrink steps 3-4).

    RateDrink (users, Dev B) calls this inside its transaction when a rating is 2 stars or lower.
    Each rating has at most one ticket:
      - no ticket yet: opens a `complaint` ticket for the rating's user, order and store
      - an unresolved ticket: only the new comment is added
      - a resolved ticket: reopened, with its store and order set from the rating's (new) order
    `comment`, if given, is added as a ChatMessage from the user. When a ticket is opened or
    reopened, the store's managers are notified, so the complaint shows in GetSupportTickets().
    Returns the ticket id.
    """
    from orders.models import Order  # read only: the rated order's store (RateDrink has checked the order)

    order = Order.objects.select_related("store").filter(id=rating.order_id).first()
    store = order.store if order else None
    comment = (comment or "").strip() or None

    with transaction.atomic():
        ticket = SupportTicket.objects.select_for_update().filter(rating=rating).first()
        opened = False
        if ticket is None:
            ticket = SupportTicket(
                user=rating.user,
                store=store,
                order_id=rating.order_id,
                rating=rating,
                type=SupportTicket.COMPLAINT,
                status=SupportTicket.OPEN,
            )
            ticket.save()
            opened = True
        elif ticket.status == SupportTicket.RESOLVED:
            ticket.status = SupportTicket.OPEN
            ticket.resolved_at = None
            ticket.resolved_by = None
            ticket.store = store
            ticket.order_id = rating.order_id
            ticket.save(update_fields=["status", "resolved_at", "resolved_by", "store", "order_id"])
            opened = True

        if comment:
            ChatMessage(ticket=ticket, sender=ChatMessage.USER, message=comment).save()

        if opened and store is not None:
            _notify_managers_of_complaint(store, order, rating)
    return ticket.id


def _notify_managers_of_complaint(store, order, rating):
    """LLD RateDrink step 4: a Notification with storeId and orderId to each manager for the store.

    A store with no manager yet has nobody to tell, which is not an error. The message holds no
    personal values; the comment stays in the ticket."""
    managers = list(managers_for(store))
    if not managers:
        logger.info("rating complaint at store %s: no managers to notify", store.id)
        return
    stars = "star" if rating.rating == 1 else "stars"
    message = f"A customer rated {rating.drink.name} {rating.rating} {stars}. See Complaints for details."
    notifications.notify(managers, notifications.OTHER, message, store=store, order=order)


# ---------------------------------------------------------------------------
# Chatbot service: support tickets for staff (LLD GetSupportTickets, ResolveSupportTicket)
# ---------------------------------------------------------------------------
MAX_NOTES_LENGTH = 1000
TICKET_STAFF_ROLES = roles.ORDER_STAFF_ROLES  # LLD: a manager or admin for the ticket's store; a super_admin


def message_to_dict(message):
    return {"id": message.id, "sender": message.sender, "message": message.message, "createdAt": message.created_at}


def ticket_to_dict(ticket, *, messages=None, latest=None):
    """A ticket for the dashboards. The user's username is shown; their email never is (LLD)."""
    data = {
        "id": ticket.id,
        "type": ticket.type,
        "status": ticket.status,
        "storeId": ticket.store_id,
        "orderId": ticket.order_id,
        "ratingId": ticket.rating_id,
        "ratingStars": ticket.rating.rating if ticket.rating_id else None,
        "username": ticket.user.username if ticket.user_id else None,
        "resolvedByUserId": ticket.resolved_by_id,
        "createdAt": ticket.created_at,
        "resolvedAt": ticket.resolved_at,
    }
    if messages is not None:
        data["messages"] = [message_to_dict(m) for m in messages]
    else:
        data["latestMessage"] = message_to_dict(latest) if latest is not None else None
    return data


def _require_ticket_staff(caller):
    if caller is None or caller.role not in TICKET_STAFF_ROLES:
        raise NotPermitted("Only a store's managers and admins can see support tickets.")


def _scoped_tickets(caller):
    """The caller's scoped SupportTicket table: their stores' tickets, or every ticket for a super_admin."""
    scope = stores_for(caller)
    return SupportTicket.objects.all() if scope is None else SupportTicket.objects.filter(store_id__in=scope)


def _opened_between(tickets, start_date, end_date) -> Q:
    """Tickets opened on the dates given, in each ticket store's local time (UTC for a ticket with no store)."""
    q = Q()
    stores = list(Store.objects.filter(id__in=tickets.values("store_id")))
    for store in stores + [None]:
        tz = ZoneInfo(store.time_zone) if store else UTC
        bounds = {}
        if start_date:
            bounds["created_at__gte"] = datetime.combine(start_date, time.min, tzinfo=tz)
        if end_date:
            bounds["created_at__lt"] = datetime.combine(end_date + timedelta(days=1), time.min, tzinfo=tz)
        q |= Q(store=store, **bounds) if store else Q(store__isnull=True, **bounds)
    return q


def get_support_tickets(
    caller, *, store_id=None, ticket_id=None, types=None, statuses=None, start_date=None, end_date=None
):
    """LLD GetSupportTickets. Escalated tickets first, then oldest first, so the longest waits are seen first.

    Without `statuses`, open and escalated tickets are listed. With `ticket_id`, only that ticket is
    returned (whatever its status), with every message; otherwise each ticket has its latest message.
    """
    _require_ticket_staff(caller)
    for value in types or []:
        if value not in TICKET_TYPES:
            raise InvalidInput(f"{value!r} is not a ticket type.", code="type_invalid")
    for value in statuses or []:
        if value not in TICKET_STATUSES:
            raise InvalidInput(f"{value!r} is not a ticket status.", code="status_invalid")
    start_date = as_date(start_date, "date_range_invalid") if start_date else None
    end_date = as_date(end_date, "date_range_invalid") if end_date else None
    if start_date and end_date and start_date > end_date:
        raise InvalidInput("The start date must be on or before the end date.", code="date_range_invalid")

    tickets = _scoped_tickets(caller).select_related("user", "rating")
    if store_id is not None:
        store = Store.objects.filter(id=as_uuid(store_id)).first()
        if store is None:
            raise NotFound("That store was not found.", code="store_not_found")
        if not is_staff_for_store(caller, store.id):
            raise NotPermitted("You can only see tickets for the stores you work with.")
        tickets = tickets.filter(store=store)

    if ticket_id is not None:
        ticket = tickets.filter(id=as_uuid(ticket_id)).first()
        if ticket is None:
            raise NotFound("That ticket was not found.", code="ticket_not_found")
        return [ticket_to_dict(ticket, messages=list(ticket.messages.order_by("created_at", "version")))]

    if types:
        tickets = tickets.filter(type__in=types)
    tickets = tickets.filter(status__in=statuses or [SupportTicket.OPEN, SupportTicket.ESCALATED])
    if start_date or end_date:
        tickets = tickets.filter(_opened_between(tickets, start_date, end_date))
    rows = sorted(tickets, key=lambda t: (t.status != SupportTicket.ESCALATED, t.created_at, str(t.id)))

    latest = {}
    for message in ChatMessage.objects.filter(ticket__in=rows).order_by("ticket_id", "-created_at", "-version"):
        latest.setdefault(message.ticket_id, message)
    return [ticket_to_dict(t, latest=latest.get(t.id)) for t in rows]


def resolve_support_ticket(caller, ticket_id, notes=None):
    """LLD ResolveSupportTicket. `notes` is sent to the user as a staff message in the ticket."""
    from orders.models import Refund  # read only: a refund still waiting for review blocks resolving

    _require_ticket_staff(caller)
    notes = (notes or "").strip() or None
    if notes and len(notes) > MAX_NOTES_LENGTH:
        raise InvalidInput(f"Notes can be at most {MAX_NOTES_LENGTH} characters.", code="notes_too_long")

    with transaction.atomic():
        ticket = _scoped_tickets(caller).select_for_update().filter(id=as_uuid(ticket_id)).first()
        if ticket is None:
            raise NotFound("That ticket was not found.", code="ticket_not_found")
        if ticket.status == SupportTicket.RESOLVED:
            raise Conflict("This ticket is already resolved.", code="ticket_already_resolved")
        if (
            ticket.type == SupportTicket.REFUND_REQUEST
            and Refund.objects.filter(support_ticket_id=ticket.id, status=Refund.REQUESTED).exists()
        ):
            raise Conflict(
                "Approve or deny the refund first. A refund request is closed when it is reviewed.",
                code="refund_pending_review",
            )
        latest = None
        if notes:
            latest = ChatMessage(ticket=ticket, sender=ChatMessage.STAFF, sender_user=caller, message=notes)
            latest.save()
        ticket.status = SupportTicket.RESOLVED
        ticket.resolved_at = timezone.now()
        ticket.resolved_by = caller
        ticket.save(update_fields=["status", "resolved_at", "resolved_by"])

        if ticket.user_id:
            message = "Your support request was resolved."
            if notes:
                message += " Open the app to see the reply."
            notifications.notify([ticket.user], notifications.OTHER, message, store=ticket.store)

    if latest is None:
        latest = ticket.messages.order_by("-created_at", "-version").first()
    ticket = SupportTicket.objects.select_related("user", "rating").get(id=ticket.id)
    return ticket_to_dict(ticket, latest=latest)


# ---------------------------------------------------------------------------
# Chatbot service: conversations (LLD SendChatMessage, GetChatConversation)
# ---------------------------------------------------------------------------
MAX_MESSAGE_LENGTH = 1000
HISTORY_FOR_MODEL = 10  # LLD: the conversation's last 10 messages, never the user's other history
REPLY_TIMEOUT_SECONDS = 15

# Server-side checks of what the customer is asking for (LLD step 3). The model's reply never decides this.
REFUND_WORDS = re.compile(r"\b(refund|refunds|refunded|return|money back)\b", re.IGNORECASE)
REMAKE_WORDS = re.compile(r"\b(redo|remade|remake|make it again)\b", re.IGNORECASE)
HUMAN_WORDS = re.compile(r"\b(human|person|manager|real person|staff member)\b", re.IGNORECASE)

ESCALATED_REPLY = "I've asked a staff member at the store to help. They'll reply here as soon as they can."
FALLBACK_REPLY = 'Sorry, I couldn\'t come up with an answer just now. Type "person" to reach a staff member.'
CONFIRM_REPLIES = {
    "refund": " If you'd like a refund for this order, press Request refund and the store will review it.",
    "remake": " If you'd like your drinks made again, press Request remake to confirm.",
}
SENDER_LABELS = {"user": "You", "ai": "CodePop assistant", "staff": "Store staff"}  # never a staff member's name


def chat_message_to_dict(message):
    return {
        "id": message.id,
        "sender": message.sender,
        "senderLabel": SENDER_LABELS[message.sender],
        "message": message.message,
        "createdAt": message.created_at,
    }


def conversation_to_dict(ticket, *, messages=None, latest=None, refund_status=None):
    data = {
        "id": ticket.id,
        "type": ticket.type,
        "status": ticket.status,
        "orderId": ticket.order_id,
        "storeId": ticket.store_id,
        "createdAt": ticket.created_at,
        "resolvedAt": ticket.resolved_at,
        "refundStatus": refund_status,
    }
    if messages is not None:
        data["messages"] = [chat_message_to_dict(m) for m in messages]
    else:
        data["latestMessage"] = chat_message_to_dict(latest) if latest is not None else None
    return data


def _check_order(caller, order_id, pickup_code):
    """The order (as GetOrderInfo returns it) if the caller placed it: their own order when signed in, or a
    guest order with its pickup code. Anything else, including a wrong code, is "not found"."""
    from orders import services as orders_services

    order = orders_services.get_order_info(caller, order_id, pickup_code)
    owner = order["userId"]
    if (caller is None and owner is not None) or (caller is not None and str(owner) != str(caller.id)):
        raise NotFound("Order not found.", code="order_not_found")
    return order


def _caller_conversations(caller, order_id, pickup_code):
    """The SupportTicket rows the caller may open: their own, or a guest's tickets about one guest order."""
    if caller is not None:
        return SupportTicket.objects.filter(user=caller)
    if order_id is None:
        raise InvalidInput("Enter your order number and pickup code to chat as a guest.", code="order_required")
    _check_order(None, order_id, pickup_code)
    return SupportTicket.objects.filter(order_id=as_uuid(order_id), user__isnull=True)


def send_chat_message(caller, message, *, ticket_id=None, order_id=None, pickup_code=None):
    """LLD SendChatMessage. Saves the customer's message, then the chatbot's reply.

    The reply comes from the AI adapter in the Celery worker (queued after this transaction commits). When
    jobs run inline (tests, CELERY_TASK_ALWAYS_EAGER) it is already saved when this returns; otherwise
    `reply` is None and `replyPending` is True, and the app polls GetChatConversation for it.
    An escalated ticket gets a fixed reply at once: a staff member will answer.
    """
    text = (message or "").strip()
    if not text or len(text) > MAX_MESSAGE_LENGTH:
        raise InvalidInput(f"Type a message of up to {MAX_MESSAGE_LENGTH:,} characters.", code="message_invalid")

    order = None
    if ticket_id is not None:
        if caller is not None and order_id is not None:
            raise InvalidInput("A conversation's order can't be changed. Start a new one.", code="order_locked")
        ticket = _caller_conversations(caller, order_id, pickup_code).filter(id=as_uuid(ticket_id)).first()
        if ticket is None:
            raise NotFound("That conversation was not found.", code="ticket_not_found")
        if ticket.status == SupportTicket.RESOLVED:
            raise Conflict(
                "This conversation is closed. Start a new one if you still need help.", code="ticket_resolved"
            )
    elif order_id is not None:
        order = _check_order(caller, order_id, pickup_code)
    elif caller is None:
        raise InvalidInput("Enter your order number and pickup code to chat as a guest.", code="order_required")

    with transaction.atomic():
        if ticket_id is None:
            ticket = SupportTicket(
                user=caller,
                order_id=order["id"] if order else None,
                store_id=order["storeId"] if order else getattr(caller, "home_store_id", None),
                type=SupportTicket.COMPLAINT if order else SupportTicket.OTHER,
                status=SupportTicket.OPEN,
            )
            ticket.save()
        else:
            ticket = SupportTicket.objects.select_for_update().get(id=ticket.id)
        sent = ChatMessage(ticket=ticket, sender=ChatMessage.USER, message=text)
        sent.save()

        suggested = None
        if ticket.order_id and REFUND_WORDS.search(text):
            suggested = "refund"
        elif ticket.order_id and REMAKE_WORDS.search(text):
            suggested = "remake"
        if HUMAN_WORDS.search(text) and ticket.status != SupportTicket.ESCALATED:
            ticket.status = SupportTicket.ESCALATED
            ticket.save(update_fields=["status"])
            _notify_staff_of_escalation(ticket)

        if ticket.status == SupportTicket.ESCALATED:
            ChatMessage(ticket=ticket, sender=ChatMessage.AI, message=ESCALATED_REPLY).save()
        else:
            ticket_pk, sent_pk = ticket.id, sent.id
            transaction.on_commit(lambda: _queue_reply(ticket_pk, sent_pk, suggested))

    reply = (
        ticket.messages.filter(sender=ChatMessage.AI, created_at__gte=sent.created_at)
        .order_by("-created_at", "-version")
        .first()
    )
    ticket.refresh_from_db()
    return {
        "ticket": conversation_to_dict(ticket),
        "message": chat_message_to_dict(sent),
        "reply": chat_message_to_dict(reply) if reply is not None else None,
        "replyPending": reply is None,
        "suggestedAction": suggested,
    }


def _notify_staff_of_escalation(ticket):
    """LLD SendChatMessage step 3: a Notification (storeId, and orderId if any) to the store's managers and
    admins. A ticket with no store, or a store with nobody assigned, has nobody to tell."""
    from orders.models import Order  # read only: notify() takes the order row

    if ticket.store_id is None:
        return
    recipients = list(managers_for(ticket.store_id)) + list(admins_for(ticket.store_id))
    if not recipients:
        return
    order = Order.objects.filter(id=ticket.order_id).first() if ticket.order_id else None
    notifications.notify(
        recipients,
        notifications.OTHER,
        "A customer asked to talk to a person. See Complaints to reply.",
        store=ticket.store,
        order=order,
    )


def _queue_reply(ticket_id, message_id, suggested_action) -> None:
    """Queue tasks.generate_chat_reply. If the job queue is down, the reply is made here instead, so the
    customer still gets an answer."""
    from . import tasks  # tasks imports this module

    if not job_queue_reachable():  # don't stall the request ~4 s on a refused connection
        generate_chat_reply(ticket_id, message_id, suggested_action)
        return
    try:
        tasks.generate_chat_reply.delay(str(ticket_id), str(message_id), suggested_action)
    except Exception as exc:  # noqa: BLE001 - a queue outage must not leave the customer without a reply
        logger.warning("Could not queue the chat reply for ticket %s (%s); replying inline.", ticket_id, exc)
        generate_chat_reply(ticket_id, message_id, suggested_action)


def generate_chat_reply(ticket_id, message_id, suggested_action=None):
    """The chatbot's reply to one customer message (LLD SendChatMessage steps 4-5). Runs in the worker.

    Safe to run twice: a message that already has a reply after it gets no second one. A reply that takes
    longer than 15 seconds, or fails, is replaced by a fixed message that offers a person.
    """
    ticket = SupportTicket.objects.filter(id=ticket_id).first()
    sent = ChatMessage.objects.filter(id=message_id, ticket_id=ticket_id).first()
    if ticket is None or sent is None or ticket.status != SupportTicket.OPEN:
        return None
    if ticket.messages.filter(sender=ChatMessage.AI, created_at__gte=sent.created_at).exists():
        return None
    recent = list(ticket.messages.order_by("-created_at", "-version")[:HISTORY_FOR_MODEL])
    conversation = [{"sender": m.sender, "message": m.message} for m in reversed(recent)]
    text = _model_reply(conversation) + CONFIRM_REPLIES.get(suggested_action, "")
    reply = ChatMessage(ticket=ticket, sender=ChatMessage.AI, message=text)
    reply.save()
    return reply


def _model_reply(conversation) -> str:
    pool = ThreadPoolExecutor(max_workers=1)
    try:
        answer = pool.submit(get_ai_provider().reply, conversation).result(timeout=REPLY_TIMEOUT_SECONDS)
        return (answer or "").strip()[:MAX_MESSAGE_LENGTH] or FALLBACK_REPLY
    except Exception as exc:  # noqa: BLE001 - timeouts and model errors get the fixed reply (LLD)
        logger.warning("Chatbot reply failed or timed out: %s", exc)
        return FALLBACK_REPLY
    finally:
        pool.shutdown(wait=False)


def _refund_statuses(ticket_ids) -> dict:
    """{ticket id: latest Refund status} for tickets with a refund (LLD GetChatConversation step 3)."""
    from orders.models import Refund  # read only

    statuses = {}
    for ticket_id, status in (
        Refund.objects.filter(support_ticket_id__in=ticket_ids)
        .order_by("created_at")
        .values_list("support_ticket_id", "status")
    ):
        statuses[ticket_id] = status
    return statuses


def get_chat_conversation(caller, *, ticket_id=None, order_id=None, pickup_code=None):
    """LLD GetChatConversation. With `ticket_id`: that conversation with every message, oldest first.
    Without it: the caller's conversations (a guest's, about one order), newest first, each with its latest
    message. Staff use GetSupportTickets instead.

    TODO(Sprint 2): ask the caller's other known stores through common.sync.known_store_fan_out (Dev A).
    """
    tickets = _caller_conversations(caller, order_id, pickup_code)
    if ticket_id is not None:
        ticket = tickets.filter(id=as_uuid(ticket_id)).first()
        if ticket is None:
            raise NotFound("That conversation was not found.", code="ticket_not_found")
        messages = list(ticket.messages.order_by("created_at", "version"))
        refund = _refund_statuses([ticket.id]).get(ticket.id)
        return {"ticket": conversation_to_dict(ticket, messages=messages, refund_status=refund)}

    rows = list(tickets.order_by("-created_at", "-version"))
    latest = {}
    for message in ChatMessage.objects.filter(ticket__in=rows).order_by("ticket_id", "-created_at", "-version"):
        latest.setdefault(message.ticket_id, message)
    refunds = _refund_statuses([t.id for t in rows])
    return {
        "tickets": [conversation_to_dict(t, latest=latest.get(t.id), refund_status=refunds.get(t.id)) for t in rows],
        "unreachableStoreIds": [],
    }
