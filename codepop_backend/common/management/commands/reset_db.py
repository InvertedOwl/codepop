"""Drop every table, re-run migrations, and optionally seed. Development only.

python manage.py reset_db --seed
"""

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import connection


class Command(BaseCommand):
    help = "Drop and recreate the dev database schema, migrate, and optionally seed (DEBUG only)."

    def add_arguments(self, parser):
        parser.add_argument("--seed", action="store_true", help="Run `seed` after migrating.")
        parser.add_argument("--yes", action="store_true", help="Don't ask for confirmation.")

    def handle(self, *args, seed=False, yes=False, **options):
        if not settings.DEBUG:
            raise CommandError("reset_db only runs with DEBUG on. It deletes every row in the database.")
        db = settings.DATABASES["default"]["NAME"]
        if not yes and input(f"This deletes ALL data in '{db}'. Type 'yes' to continue: ").strip() != "yes":
            raise CommandError("Canceled.")
        with connection.cursor() as cur:
            cur.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public;")
        self.stdout.write("Schema dropped. Migrating...")
        call_command("migrate", verbosity=0)
        if seed:
            call_command("seed")
        self.stdout.write(self.style.SUCCESS("Database reset."))
