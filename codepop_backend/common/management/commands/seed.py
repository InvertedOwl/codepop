"""Create the development / test dataset (Requirements > Test Data). Safe to run twice.

    python manage.py seed

Each app's data lives in its own `<app>/seed.py` (see common/seeding.py). Every account it
creates uses the password in SEED_PASSWORD (.env).
"""

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from common.seeding import collect_seed_steps


class Command(BaseCommand):
    help = "Seed regions, hubs, stores, ingredients, menu drinks, inventory, and one account per role."

    def handle(self, *args, **options):
        ctx = {"password": settings.SEED_PASSWORD}
        with transaction.atomic():
            for _order, _app, step in collect_seed_steps():
                step(ctx)
        counts = ", ".join(
            f"{len(ctx[key])} {label}"
            for key, label in (
                ("regions", "regions"),
                ("hubs", "hubs"),
                ("stores", "stores"),
                ("ingredients", "ingredients"),
                ("drinks", "menu drinks"),
            )
            if key in ctx
        )
        self.stdout.write(self.style.SUCCESS(f"Seeded {counts}."))
        self.stdout.write("Accounts use the password from SEED_PASSWORD. Try username 'customer' or 'superadmin'.")
