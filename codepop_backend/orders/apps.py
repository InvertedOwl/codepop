"""LLD Order Management Module: orders, payments, refunds, pickup codes."""

from django.apps import AppConfig


class OrdersConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "orders"
    verbose_name = "Order Management"

    def ready(self):
        from . import signals, tasks  # noqa: F401  (connect the sync and node_reconnected receivers)
