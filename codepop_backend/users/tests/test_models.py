from django.db import IntegrityError, transaction
from django.test import TestCase

from common.encryption import email_hash
from common.testing import make_store, make_user
from users import roles
from users.models import Preference, Region, StoreHours, User


class UserModelTests(TestCase):
    def setUp(self):
        self.store = make_store()

    def test_name_and_email_are_encrypted_at_rest(self):
        user = make_user(self.store, "bob")
        from django.db import connection

        with connection.cursor() as cur:
            cur.execute('SELECT name, email, email_hash FROM "userTable" WHERE id = %s', [user.id])
            raw_name, raw_email, raw_hash = cur.fetchone()
        self.assertNotIn("Bob", raw_name)
        self.assertNotIn("bob@example.com", raw_email)
        self.assertEqual(raw_hash, email_hash("BOB@example.com "))
        self.assertEqual(User.objects.get(id=user.id).email, "bob@example.com")

    def test_sync_fields_are_stamped(self):
        user = make_user(self.store)
        self.assertIsNotNone(user.version)
        self.assertEqual(str(user.origin_node_id), str(self.store.node.id))
        first_version = user.version
        user.location_opt_in = True
        user.save(update_fields=["location_opt_in"])
        user.refresh_from_db()
        self.assertGreater(user.version, first_version)

    def test_only_logistics_managers_have_a_region(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_user(self.store, "lm", role=roles.LOGISTICS_MANAGER)
        lm = make_user(self.store, "lm2", role=roles.LOGISTICS_MANAGER, region=Region.objects.get(name="C"))
        self.assertEqual(lm.region.name, "C")

    def test_email_hash_is_unique(self):
        make_user(self.store, "first")
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create_user(
                "second", "x-Pass-1234", name="S", email="FIRST@example.com", home_store=self.store
            )


class DeterministicIdTests(TestCase):
    def test_same_fields_give_same_id_on_any_node(self):
        store = make_store()
        hours = StoreHours.objects.get(store=store, day_of_week=0)
        self.assertEqual(hours.id, StoreHours.deterministic_id_for(store.id, 0))

    def test_preference_id_is_deterministic(self):
        from common.testing import make_ingredient

        store = make_store()
        user = make_user(store)
        ing = make_ingredient("Vanilla", "syrup")
        pref = Preference(user=user, ingredient=ing, preference_type="like")
        pref.save()
        self.assertEqual(pref.id, Preference.deterministic_id_for(user.id, ing.id))
