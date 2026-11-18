"""Sprint 2 week 1 sync engine: outbox writes, tombstones, sync tiers (LLD > System tables)."""

from decimal import Decimal

from django.apps import apps
from django.conf import settings
from django.db import transaction
from django.test import TestCase

from catalog.models import Drink, DrinkIngredient, Inventory
from common.models import SyncedModel, SyncOutbox, SyncTombstone
from common.outbox import applying_remote_changes, canonical_bytes
from common.sync import delete_synced, is_tombstoned, write_tombstone
from common.sync_tiers import TIERS
from common.testing import make_drink, make_user, make_world
from users import keys
from users.models import FavoriteDrink


def outbox_for(obj):
    return list(SyncOutbox.objects.filter(entity_id=obj.pk).order_by("sequence"))


class OutboxTests(TestCase):
    def setUp(self):
        self.world = make_world()

    def test_save_writes_create_then_update(self):
        user = make_user(self.world.store, "alice")
        user.location_opt_in = True
        user.save(update_fields=["location_opt_in"])
        rows = outbox_for(user)
        self.assertEqual([r.operation for r in rows], ["create", "update"])
        self.assertLess(rows[0].sequence, rows[1].sequence)
        self.assertEqual(rows[1].version, user.version)
        self.assertEqual(rows[1].payload["location_opt_in"], True)
        self.assertEqual(str(rows[1].origin_node_id), settings.NODE_ID)

    def test_signature_verifies_with_the_origin_node(self):
        user = make_user(self.world.store, "alice")
        row = outbox_for(user)[0]
        body = canonical_bytes(row.entity_type, row.entity_id, row.operation, row.payload, row.version)
        self.assertTrue(keys.verify(row.origin_node_id, body, row.signature))
        self.assertFalse(keys.verify(row.origin_node_id, body + b"tampered", row.signature))

    def test_personal_data_stays_encrypted_in_the_payload(self):
        user = make_user(self.world.store, "alice")
        payload = outbox_for(user)[0].payload
        self.assertNotIn("alice@example.com", str(payload))
        self.assertTrue(payload["email"])  # the ciphertext is sent

    def test_inventory_cache_columns_are_not_sent(self):
        inv = Inventory.objects.get(store=self.world.store, ingredient=self.world.ingredients["coke"])
        payload = outbox_for(inv)[-1].payload
        self.assertNotIn("quantity", payload)
        self.assertNotIn("last_updated", payload)
        self.assertIn("threshold_level", payload)

    def test_refreshing_the_stock_cache_is_not_a_synced_change(self):
        from catalog.services import record_inventory_change

        inv = Inventory.objects.get(store=self.world.store, ingredient=self.world.ingredients["coke"])
        version, rows = inv.version, len(outbox_for(inv))
        record_inventory_change(inv, Decimal("-5"), "waste")  # the usage row syncs; the cache doesn't
        inv.refresh_from_db()
        self.assertEqual((inv.quantity, inv.version, len(outbox_for(inv))), (Decimal("95"), version, rows))

    def test_a_rolled_back_change_leaves_no_outbox_row(self):
        before = SyncOutbox.objects.count()
        with self.assertRaises(RuntimeError), transaction.atomic():
            make_user(self.world.store, "ghost")
            raise RuntimeError("roll back")
        self.assertEqual(SyncOutbox.objects.count(), before)

    def test_applying_a_peer_change_keeps_its_sync_fields_and_writes_nothing(self):
        user = make_user(self.world.store, "alice")
        before = SyncOutbox.objects.count()
        with applying_remote_changes():
            user.version = 42
            user.name = "From a peer"
            user.save()
        user.refresh_from_db()
        self.assertEqual(user.version, 42)
        self.assertEqual(SyncOutbox.objects.count(), before)


class TombstoneTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.user = make_user(self.world.store, "alice")

    def test_delete_writes_a_tombstone_and_one_outbox_row(self):
        fav = FavoriteDrink(user=self.user, drink=self.world.drinks["dirty_coke"])
        fav.save()
        fav_id = fav.pk  # Django sets pk to None after a delete
        delete_synced(fav)
        self.assertFalse(FavoriteDrink.objects.filter(pk=fav_id).exists())
        tomb = SyncTombstone.objects.get(entity_type="favoriteDrink", entity_id=fav_id)
        last = SyncOutbox.objects.filter(entity_id=fav_id).order_by("sequence").last()
        self.assertEqual((last.operation, last.version, last.payload), ("delete", tomb.version, {"id": str(fav_id)}))

    def test_plain_delete_on_a_synced_row_also_tombstones(self):
        fav = FavoriteDrink(user=self.user, drink=self.world.drinks["dirty_coke"])
        fav.save()
        fav_id = fav.pk
        fav.delete()
        self.assertTrue(SyncTombstone.objects.filter(entity_id=fav_id).exists())

    def test_cascaded_rows_get_tombstones_but_no_outbox_rows(self):
        drink = make_drink("Throwaway", [(self.world.ingredients["coke"], 12), (self.world.ingredients["lime"], 2)])
        child_ids = list(DrinkIngredient.objects.filter(drink=drink).values_list("id", flat=True))
        drink_id = drink.pk
        delete_synced(drink)
        self.assertEqual(SyncTombstone.objects.filter(entity_id__in=child_ids).count(), 2)
        versions = set(
            SyncTombstone.objects.filter(entity_id__in=[drink_id, *child_ids]).values_list("version", flat=True)
        )
        self.assertEqual(len(versions), 1)  # every tombstone carries the delete's version
        self.assertFalse(SyncOutbox.objects.filter(entity_id__in=child_ids, operation="delete").exists())
        self.assertFalse(Drink.objects.filter(pk=drink_id).exists())

    def test_tombstone_only_moves_forward(self):
        fav = FavoriteDrink(user=self.user, drink=self.world.drinks["dirty_coke"])
        fav.save()
        write_tombstone("favoriteDrink", fav.pk, 100)
        write_tombstone("favoriteDrink", fav.pk, 50)
        self.assertTrue(is_tombstoned("favoriteDrink", fav.pk, 99))  # a late change is ignored
        self.assertFalse(is_tombstoned("favoriteDrink", fav.pk, 101))  # a newer re-add wins
        write_tombstone("favoriteDrink", fav.pk, 200)
        self.assertEqual(SyncTombstone.objects.get(entity_id=fav.pk).version, 200)


class SyncTierTests(TestCase):
    def test_every_synced_table_has_a_tier(self):
        tables = {m._meta.db_table for m in apps.get_models() if issubclass(m, SyncedModel)}
        self.assertEqual(sorted(tables - set(TIERS)), [])

    def test_quantity_is_still_maintained_locally(self):
        world = make_world()
        inv = Inventory.objects.get(store=world.store, ingredient=world.ingredients["coke"])
        self.assertEqual(inv.quantity, Decimal("100"))
