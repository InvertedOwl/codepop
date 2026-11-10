"""AI Chatbot Module services (LLD > AI Chatbot Module). Owned by Dev F; the Refund and Remake
services go in `refunds.py` and `remakes.py` (Dev E, Sprint 3).

Contract for other apps:
    open_rating_complaint(rating, comment=None) -> ticket id | None   (called by RateDrink)
"""

import logging

logger = logging.getLogger("codepop.chatbot")


def open_rating_complaint(rating, comment: str | None = None):
    """Open or reopen the complaint SupportTicket for a low rating (LLD RateDrink steps 3-4).

    RateDrink (users, Dev B) calls this when a rating is 2 stars or lower. One ticket per rating:
    an unresolved ticket gets the new comment; a resolved one is reopened. The store's managers
    are notified. Returns the ticket id.

    Phase 0 stub: there is no supportTicket table yet, so it only logs and returns None.
    """
    # TODO(Sprint 2, Dev F): supportTicket + chatMessage rows, then notify the store's managers.
    logger.info("rating complaint: rating=%s comment=%r", getattr(rating, "id", rating), comment)
    return None
