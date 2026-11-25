"""AI Chatbot Module services (LLD > AI Chatbot Module). Owned by Dev F; the Refund and Remake
services go in `refunds.py` and `remakes.py` (Dev E, Sprint 3).

Contract for other apps:
    open_rating_complaint(rating, comment=None) -> ticket id   (called by RateDrink)
"""

import logging

from django.db import transaction

from notifications import services as notifications
from users.scope import managers_for

from .models import ChatMessage, SupportTicket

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
