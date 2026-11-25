"""Seed data for the `chatbot` app: two waiting support tickets, so the manager dashboard's Complaints panel
has something to show. See common/seeding.py for the step order numbers and what earlier steps leave in `ctx`."""

from common.seeding import get_or_save

from .models import ChatMessage, SupportTicket


def seed_support_tickets(ctx):
    """A complaint and an escalated question from the demo customer, at their home store."""
    customer = ctx["users"]["customer"]
    store = customer.home_store
    complaint = get_or_save(
        SupportTicket,
        {"user": customer, "store": store, "type": SupportTicket.COMPLAINT},
        status=SupportTicket.OPEN,
    )
    get_or_save(
        ChatMessage, {"ticket": complaint, "sender": ChatMessage.USER}, message="My drink was flat and barely cold."
    )
    question = get_or_save(
        SupportTicket,
        {"user": customer, "store": store, "type": SupportTicket.OTHER},
        status=SupportTicket.ESCALATED,
    )
    get_or_save(
        ChatMessage,
        {"ticket": question, "sender": ChatMessage.USER},
        message="Can I talk to a person? My order was missing an add-in.",
    )
    get_or_save(
        ChatMessage,
        {"ticket": question, "sender": ChatMessage.AI},
        message="I've asked a staff member to help. They'll reply here soon.",
    )


SEED_STEPS = [(80, seed_support_tickets)]
