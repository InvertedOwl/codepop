"""Background jobs for the `chatbot` app. Each job only calls a service (common.scheduling collects
PERIODIC_TASKS; this app has no scheduled jobs)."""

from celery import shared_task

from . import services


@shared_task
def generate_chat_reply(ticket_id, message_id, suggested_action=None):
    """LLD SendChatMessage step 4: the chatbot's reply, made in the worker where the model is loaded once."""
    reply = services.generate_chat_reply(ticket_id, message_id, suggested_action)
    return str(reply.id) if reply is not None else None


PERIODIC_TASKS: dict = {}
