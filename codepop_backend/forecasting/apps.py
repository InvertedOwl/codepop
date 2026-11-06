"""LLD Supply Forecasting Module (Sprint 2/3): usage imports and forecasts."""

from django.apps import AppConfig


class ForecastingConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "forecasting"
    verbose_name = "Supply Forecasting"
