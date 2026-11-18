"""Composite foreign keys that keep orders and coolers at the same store (LLD orderTable and
pickupCooler notes). Django foreign keys cover one column, so these are raw SQL. Raw SQL does not
get Django's DEFERRABLE INITIALLY DEFERRED default, so it is declared here (LLD Conventions > Sync
order). MATCH SIMPLE (the default) skips the check while cooler_id / current_order_id is null."""

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("orders", "0002_pickup_cooler"),
    ]

    operations = [
        migrations.RunSQL(
            sql=[
                'ALTER TABLE "orderTable" ADD CONSTRAINT "order_cooler_same_store" '
                'FOREIGN KEY ("store_id", "cooler_id") REFERENCES "pickupCooler" ("store_id", "id") '
                "DEFERRABLE INITIALLY DEFERRED",
                'ALTER TABLE "pickupCooler" ADD CONSTRAINT "cooler_order_same_store" '
                'FOREIGN KEY ("store_id", "current_order_id") REFERENCES "orderTable" ("store_id", "id") '
                "DEFERRABLE INITIALLY DEFERRED",
            ],
            reverse_sql=[
                'ALTER TABLE "pickupCooler" DROP CONSTRAINT "cooler_order_same_store"',
                'ALTER TABLE "orderTable" DROP CONSTRAINT "order_cooler_same_store"',
            ],
        ),
    ]
