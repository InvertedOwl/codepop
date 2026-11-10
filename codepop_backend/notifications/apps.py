"""Notifications (LLD User Management: notification, notificationIngredient, pushDevice).

A separate app so `users`, the base app, does not need foreign keys to machines, inventory,
orders and QR codes (ADR 005). The tables and LLD functions are unchanged.
"""

from django.apps import AppConfig


class NotificationsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "notifications"
    verbose_name = "Notifications"
