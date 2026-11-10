"""Seed data, split by app. `manage.py seed` runs every app's steps in order.

Each app owns `<app>/seed.py`, which declares its steps:

    SEED_STEPS = [(40, seed_coolers)]      # (order, function)

    def seed_coolers(ctx):                  # ctx: dict shared by all steps
        for store in ctx["stores"].values():
            ...

Steps run in ascending order inside one transaction. Every step must be safe to run twice
(use get_or_save). Reserved order numbers, so each app can add steps without editing anyone
else's file:

    10 users (regions, hubs, stores, nodes)   50 maintenance      80 chatbot
    20 catalog (ingredients, menu, stock)     60 forecasting      90 notifications
    30 users (accounts)                       70 ai_recommendation
    40 orders

What earlier steps leave in ctx: "password", "regions", "hubs", "stores" (by name),
"ingredients" (by name), "drinks" (menu drinks by name), "users" (by username).
"""

from importlib import import_module

from django.apps import apps
from django.core.exceptions import ImproperlyConfigured


def get_or_save(model, lookup: dict, **defaults):
    """get_or_create that goes through Model.save(), so sync fields and deterministic ids are set."""
    obj = model.objects.filter(**lookup).first()
    if obj is None:
        obj = model(**lookup, **defaults)
        obj.save()
    return obj


def collect_seed_steps() -> list:
    """Every installed app's SEED_STEPS, sorted by order number."""
    steps = []
    for config in apps.get_app_configs():
        module_name = f"{config.name}.seed"
        try:
            module = import_module(module_name)
        except ModuleNotFoundError as exc:
            if exc.name == module_name:
                continue
            raise
        for order, step in getattr(module, "SEED_STEPS", []):
            if not callable(step):
                raise ImproperlyConfigured(f"{module_name}: seed step {step!r} is not a function.")
            steps.append((order, config.name, step))
    steps.sort(key=lambda s: (s[0], s[1]))
    return steps
