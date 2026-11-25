"""Test data for the chatbot app (common/testing.py is frozen)."""

from django.utils import timezone

from chatbot.models import ChatMessage, SupportTicket
from common.testing import make_user
from orders import services as orders_services
from users import roles
from users.models import StaffAssignment


def make_staff(store, username="manny", role=roles.MANAGER):
    """A manager (or another store-scoped role) assigned to `store`."""
    user = make_user(store, username, role=role)
    StaffAssignment(user=user, store=store).save()
    return user


def make_order(user, store, drink, quantity=1):
    """An unpaid order for one drink, as the customer would place it."""
    return orders_services.create_order(
        user, store_id=store.id, items=[(drink.id, quantity)], start_method="start_button"
    )


def make_ticket(*, user=None, store=None, type=SupportTicket.COMPLAINT, status=SupportTicket.OPEN, **extra):
    if status == SupportTicket.RESOLVED:
        extra.setdefault("resolved_at", timezone.now())
    ticket = SupportTicket(user=user, store=store, type=type, status=status, **extra)
    ticket.save()
    return ticket


def make_message(ticket, message="Hello", sender=ChatMessage.USER, sender_user=None):
    msg = ChatMessage(ticket=ticket, sender=sender, sender_user=sender_user, message=message)
    msg.save()
    return msg
