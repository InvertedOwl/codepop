"""Gather every app's periodic jobs into one Celery beat schedule.

Each app declares its own jobs in `<app>/tasks.py`, next to the code they run:

    PERIODIC_TASKS = {
        "orders.process_queued_payments": {
            "task": "orders.tasks.process_queued_payments",
            "schedule": 300,  # seconds, or a celery.schedules.crontab(...)
        },
    }

Rules (checked here, so a mistake fails fast instead of silently never running):
  - every key and every `task` name starts with the app's own label (`orders.`),
    so one app can never schedule or overwrite another app's job;
  - every entry has `task` and `schedule`;
  - a key is used only once across all apps.
"""

from importlib import import_module

from django.apps import apps
from django.core.exceptions import ImproperlyConfigured


def merge_schedules(per_app: dict[str, dict]) -> dict:
    """Check and merge {app_name: PERIODIC_TASKS} into one beat schedule."""
    schedule = {}
    for app_name, entries in per_app.items():
        prefix = f"{app_name}."
        for key, entry in entries.items():
            if not key.startswith(prefix):
                raise ImproperlyConfigured(f"{app_name}.tasks: periodic task key {key!r} must start with {prefix!r}.")
            if not isinstance(entry, dict) or "task" not in entry or "schedule" not in entry:
                raise ImproperlyConfigured(f"{app_name}.tasks: {key!r} needs both 'task' and 'schedule'.")
            if not str(entry["task"]).startswith(prefix):
                raise ImproperlyConfigured(f"{app_name}.tasks: {key!r} may only run a task from {app_name}.")
            if key in schedule:
                raise ImproperlyConfigured(f"Periodic task {key!r} is declared twice.")
            schedule[key] = entry
    return schedule


def collect_periodic_tasks() -> dict:
    """Import `<app>.tasks` for each installed CodePop app and merge their PERIODIC_TASKS."""
    if not apps.ready:  # e.g. called from the Celery process before Django has started
        import django

        django.setup()
    per_app = {}
    for config in apps.get_app_configs():
        module_name = f"{config.name}.tasks"
        try:
            module = import_module(module_name)
        except ModuleNotFoundError as exc:
            if exc.name == module_name:
                continue  # Django's own apps and third-party apps have no tasks module
            raise
        per_app[config.name] = getattr(module, "PERIODIC_TASKS", {})
    return merge_schedules(per_app)
