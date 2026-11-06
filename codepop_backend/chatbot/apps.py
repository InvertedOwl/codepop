"""LLD AI Chatbot Module (Sprint 3): support chat, refund requests, remakes."""

from django.apps import AppConfig


class ChatbotConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "chatbot"
    verbose_name = "AI Chatbot"
