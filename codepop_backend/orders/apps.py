"""LLD Order Management Module: orders, payments, refunds, pickup codes."""

from django.apps import AppConfig


class OrdersConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "orders"
    verbose_name = "Order Management"

    def ready(self):
        from . import tasks  # noqa: F401  (connects the node_reconnected receiver)
