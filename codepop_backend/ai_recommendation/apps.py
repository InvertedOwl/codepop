"""LLD AI Recommendation Module: drink generation and taste profiles."""

from django.apps import AppConfig


class AiRecommendationConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "ai_recommendation"
    verbose_name = "AI Recommendation"
