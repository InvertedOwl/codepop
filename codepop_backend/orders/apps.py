"""LLD Order Management Module: orders, payments, refunds, pickup codes."""

from django.apps import AppConfig


class OrdersConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "orders"
    verbose_name = "Order Management"
