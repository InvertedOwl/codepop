"""LLD Machine Maintenance Module (Sprint 2): machines, schedules, safety rules."""

from django.apps import AppConfig


class MaintenanceConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "maintenance"
    verbose_name = "Machine Maintenance"
