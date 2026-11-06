"""LLD User Management Module: users, stores, regions, nodes, auth, preferences, favorites."""

from django.apps import AppConfig


class UsersConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "users"
    verbose_name = "User Management"

    def ready(self):
        from . import schema  # noqa: F401 - registers the API docs auth scheme
