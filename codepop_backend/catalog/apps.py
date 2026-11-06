"""LLD Soda Catalog Module: ingredients, drinks, inventory."""

from django.apps import AppConfig


class CatalogConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "catalog"
    verbose_name = "Soda Catalog"
