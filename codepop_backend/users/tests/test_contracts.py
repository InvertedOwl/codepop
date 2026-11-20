"""Contracts the users app provides to other slices (Phase 0)."""

from decimal import Decimal

from django.contrib.auth.models import AnonymousUser
from django.test import TestCase
from django.utils import timezone

from common.testing import make_store, make_user, make_world
from users import keys, roles
from users.models import Node, Region, StaffAssignment, User
from users.scope import admins_for, is_staff_for_store, managers_for, repair_staff_for, stores_for
from users.services import get_ratings_for
from users.tests.factories import make_rating


def assign(user, *stores):
    for store in stores:
        StaffAssignment(user=user, store=store).save()
    return user


class RecipientTests(TestCase):
    """managers_for / admins_for / repair_staff_for(store): Accounts -> Orders, Inventory, Maintenance, AI."""

    def setUp(self):
        world = make_world(stocked=False)
        self.store = world.store
        self.ogden = make_store("Ogden")

    def staff(self, username, role, *stores, **extra):
        return assign(make_user(self.store, username, role=role, **extra), *(stores or (self.store,)))

    def test_staff_lists_include_only_active_staff_of_that_store(self):
        manager = self.staff("mgr", roles.MANAGER)
        admin = self.staff("adm", roles.ADMIN)
        repair = self.staff("fix", roles.REPAIR_STAFF)
        self.staff("cold", roles.MANAGER, is_frozen=True)
        make_user(self.store, "unassigned", role=roles.MANAGER)  # home store only, no assignment

        self.assertEqual(list(managers_for(self.store)), [manager])
        self.assertEqual(list(admins_for(self.store.id)), [admin])
        self.assertEqual(list(repair_staff_for(self.store)), [repair])

    def test_deleted_staff_are_left_out(self):
        manager = self.staff("mgr", roles.MANAGER)
        User.objects.filter(id=manager.id).update(
            deleted_at=timezone.now(), name=None, email=None, email_hash=None
        )  # a deletion that arrived by sync, before its assignment's tombstone
        self.assertEqual(list(managers_for(self.store)), [])

    def test_staff_of_another_store_are_left_out(self):
        here = self.staff("here", roles.MANAGER)
        self.staff("there", roles.MANAGER, self.ogden)
        self.assertEqual(list(managers_for(self.store)), [here])

    def test_repair_staff_at_several_stores_are_listed_once_at_each(self):
        repair = self.staff("fix", roles.REPAIR_STAFF, self.store, self.ogden)
        self.assertEqual(list(repair_staff_for(self.store)), [repair])
        self.assertEqual(list(repair_staff_for(self.ogden)), [repair])

    def test_the_store_can_be_given_as_a_store_an_id_or_a_string(self):
        manager = self.staff("mgr", roles.MANAGER)
        for store in (self.store, self.store.id, str(self.store.id)):
            with self.subTest(store=type(store).__name__):
                self.assertEqual(list(managers_for(store)), [manager])

    def test_a_store_with_no_staff_has_empty_lists(self):
        self.assertFalse(managers_for(self.ogden).exists())
        self.assertFalse(admins_for(self.ogden).exists())
        self.assertFalse(repair_staff_for(self.ogden).exists())


class StoreScopeTests(TestCase):
    """stores_for(user) and is_staff_for_store(user, store_id): the permission check Orders, Catalog and AI use."""

    def setUp(self):
        world = make_world(stocked=False)
        self.store = world.store
        self.ogden = make_store("Ogden")  # region C, like the first store
        self.provo = make_store("Provo", Region.objects.create(name="D"))

    def test_a_super_admin_covers_every_store(self):
        sue = make_user(self.store, "sue", role=roles.SUPER_ADMIN)
        self.assertIsNone(stores_for(sue))
        self.assertTrue(is_staff_for_store(sue, self.provo.id))

    def test_store_staff_cover_exactly_their_assigned_stores(self):
        manager = assign(make_user(self.store, "mgr", role=roles.MANAGER), self.store)
        repair = assign(make_user(self.store, "fix", role=roles.REPAIR_STAFF), self.ogden, self.provo)
        self.assertEqual(stores_for(manager), {self.store.id})
        self.assertEqual(stores_for(repair), {self.ogden.id, self.provo.id})
        self.assertTrue(is_staff_for_store(manager, self.store.id))
        self.assertFalse(is_staff_for_store(manager, self.ogden.id))
        self.assertFalse(is_staff_for_store(repair, self.store.id))  # home store is not an assignment

    def test_a_logistics_manager_covers_every_store_in_their_region(self):
        lou = make_user(self.store, "lou", role=roles.LOGISTICS_MANAGER, region=self.store.region)
        self.assertEqual(stores_for(lou), {self.store.id, self.ogden.id})
        self.assertFalse(is_staff_for_store(lou, self.provo.id))

    def test_customers_and_guests_cover_no_stores(self):
        alice = make_user(self.store, "alice")
        for user in (alice, None, AnonymousUser()):
            with self.subTest(user=user):
                self.assertEqual(stores_for(user), set())
                self.assertFalse(is_staff_for_store(user, self.store.id))

    def test_a_store_id_given_as_a_string_is_matched(self):
        manager = assign(make_user(self.store, "mgr", role=roles.MANAGER), self.store)
        self.assertTrue(is_staff_for_store(manager, str(self.store.id)))
        self.assertFalse(is_staff_for_store(manager, str(self.ogden.id)))

    def test_a_store_id_that_is_not_a_uuid_is_not_covered(self):
        manager = assign(make_user(self.store, "mgr", role=roles.MANAGER), self.store)
        self.assertFalse(is_staff_for_store(manager, "not-a-store"))
        self.assertFalse(is_staff_for_store(manager, None))


class RatingsContractTests(TestCase):
    """get_ratings_for(user=None, drink_ids=None): Accounts -> Inventory (GetMenu) and AI (taste profile)."""

    def setUp(self):
        world = make_world(stocked=False)
        self.alice = make_user(world.store, "alice")
        self.bob = make_user(world.store, "bob")
        self.carol = make_user(world.store, "carol")
        self.coke = world.drinks["dirty_coke"]
        self.sprite = world.drinks["cherry_sprite"]

    def test_an_unrated_drink_has_an_empty_summary(self):
        self.assertEqual(
            get_ratings_for(drink_ids=[self.coke.id]),
            {self.coke.id: {"averageRating": None, "ratingCount": 0, "userRating": None}},
        )

    def test_average_and_count_cover_every_users_rating(self):
        make_rating(self.alice, self.coke, 5)
        make_rating(self.bob, self.coke, 4)
        make_rating(self.carol, self.coke, 4)
        summary = get_ratings_for(drink_ids=[self.coke.id])[self.coke.id]
        self.assertEqual(summary["averageRating"], Decimal("4.33"))
        self.assertEqual(summary["ratingCount"], 3)

    def test_one_star_ratings_count_toward_the_average(self):
        make_rating(self.alice, self.coke, 1)
        make_rating(self.bob, self.coke, 4)
        self.assertEqual(get_ratings_for(drink_ids=[self.coke.id])[self.coke.id]["averageRating"], Decimal("2.50"))

    def test_user_rating_is_that_users_own(self):
        make_rating(self.alice, self.coke, 5)
        make_rating(self.bob, self.coke, 1)
        self.assertEqual(get_ratings_for(self.alice, [self.coke.id])[self.coke.id]["userRating"], 5)
        self.assertIsNone(get_ratings_for(self.carol, [self.coke.id])[self.coke.id]["userRating"])
        self.assertIsNone(get_ratings_for(None, [self.coke.id])[self.coke.id]["userRating"])

    def test_no_drink_ids_means_every_rated_drink(self):
        make_rating(self.alice, self.coke, 3)
        self.assertEqual(set(get_ratings_for()), {self.coke.id})

    def test_an_empty_list_means_no_drinks(self):
        make_rating(self.alice, self.coke, 3)
        self.assertEqual(get_ratings_for(drink_ids=[]), {})

    def test_results_are_keyed_by_the_ids_as_given(self):
        make_rating(self.alice, self.coke, 3)
        as_text = str(self.coke.id)
        result = get_ratings_for(drink_ids=[as_text, self.sprite.id, "not-a-uuid"])
        self.assertEqual(set(result), {as_text, self.sprite.id, "not-a-uuid"})
        self.assertEqual(result[as_text]["ratingCount"], 1)
        self.assertEqual(result["not-a-uuid"]["ratingCount"], 0)

    def test_uses_at_most_two_queries_however_many_drinks(self):
        make_rating(self.alice, self.coke, 3)
        make_rating(self.alice, self.sprite, 4)
        with self.assertNumQueries(2):
            get_ratings_for(self.alice, [self.coke.id, self.sprite.id])


class NodeKeyContractTests(TestCase):
    def test_signatures_verify_and_revoked_keys_do_not(self):
        world = make_world()
        node = Node.objects.get(store=world.store)
        signature = keys.sign(b"batch")
        self.assertTrue(keys.verify(node.id, b"batch", signature))
        self.assertFalse(keys.verify(node.id, b"other batch", signature))
        node.key_revoked_at = timezone.now()
        node.save()
        self.assertFalse(keys.verify(node.id, b"batch", signature))
