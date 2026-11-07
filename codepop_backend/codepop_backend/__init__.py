"""Load the Celery app whenever Django starts, so `task.delay()` uses CodePop's broker settings."""

from .celery import app as celery_app

__all__ = ("celery_app",)
