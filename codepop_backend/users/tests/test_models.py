import uuid

from django.conf import settings
from django.db import IntegrityError, transaction
from django.test import TestCase

from common.clock import clock
from common.encryption import email_hash
from common.testing import make_store, make_user, make_world
from users import roles
from users.models import Preference, Rating, Region, StoreHours, User
from users.tests.factories import make_rating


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


class RatingModelTests(TestCase):
    """LLD > Database tables > Rating Table (`rating`)."""

    def setUp(self):
        world = make_world(stocked=False)
        self.user = make_user(world.store)
        self.drink = world.drinks["dirty_coke"]

    def test_uses_the_lld_table_name(self):
        self.assertEqual(Rating._meta.db_table, "rating")

    def test_rating_can_be_1_to_5_stars(self):
        other = make_world_drink("Plain Coke")
        self.assertEqual(make_rating(self.user, self.drink, 1).rating, 1)
        self.assertEqual(make_rating(self.user, other, 5).rating, 5)

    def test_rating_of_0_is_rejected(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_rating(self.user, self.drink, 0)

    def test_rating_above_5_is_rejected(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_rating(self.user, self.drink, 6)

    def test_one_rating_per_user_and_drink(self):
        make_rating(self.user, self.drink, 4)
        # bulk_create skips save(), so the row gets a random id and only the unique
        # constraint on (user, drink) can stop it.
        duplicate = Rating(
            id=uuid.uuid4(),
            user=self.user,
            drink=self.drink,
            order_id=uuid.uuid4(),
            rating=2,
            origin_node_id=settings.NODE_ID,
            version=clock.now(),
        )
        with self.assertRaises(IntegrityError), transaction.atomic():
            Rating.objects.bulk_create([duplicate])

    def test_id_is_deterministic_from_user_and_drink(self):
        rating = make_rating(self.user, self.drink)
        self.assertEqual(rating.id, Rating.deterministic_id_for(self.user.id, self.drink.id))

    def test_order_id_has_no_database_foreign_key(self):
        # The order lives on its store's node, so any id is accepted here; RateDrink checks it.
        rating = make_rating(self.user, self.drink, order_id=uuid.uuid4())
        rating.refresh_from_db()
        self.assertIsInstance(rating.order_id, uuid.UUID)
        self.assertFalse(Rating._meta.get_field("order_id").is_relation)

    def test_comment_is_optional_and_created_at_is_set(self):
        rating = make_rating(self.user, self.drink)
        self.assertIsNone(rating.comment)
        self.assertIsNotNone(rating.created_at)
        commented = make_rating(self.user, make_world_drink("Plain Coke"), 1, comment="Too sweet")
        self.assertEqual(commented.comment, "Too sweet")

    def test_sync_fields_are_stamped(self):
        rating = make_rating(self.user, self.drink)
        self.assertIsNotNone(rating.version)
        self.assertEqual(str(rating.origin_node_id), settings.NODE_ID)


def make_world_drink(name):
    from common.testing import make_drink, make_ingredient

    return make_drink(name, [(make_ingredient(f"{name} soda", "soda"), 12)])
