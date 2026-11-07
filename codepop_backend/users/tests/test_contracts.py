"""Contracts the users app provides to other slices (Phase 0)."""

from django.test import TestCase
from django.utils import timezone

from common.testing import make_user, make_world
from users import keys, roles
from users.models import Node, StaffAssignment
from users.scope import admins_for, managers_for, repair_staff_for
from users.services import get_ratings_for


class RecipientTests(TestCase):
    def test_staff_lists_include_only_active_staff_of_that_store(self):
        world = make_world()
        manager = make_user(world.store, "mgr", role=roles.MANAGER)
        admin = make_user(world.store, "adm", role=roles.ADMIN)
        repair = make_user(world.store, "fix", role=roles.REPAIR_STAFF)
        frozen = make_user(world.store, "cold", role=roles.MANAGER, is_frozen=True)
        make_user(world.store, "elsewhere", role=roles.MANAGER)  # not assigned to this store
        for user in (manager, admin, repair, frozen):
            StaffAssignment(user=user, store=world.store).save()

        self.assertEqual(list(managers_for(world.store)), [manager])
        self.assertEqual(list(admins_for(world.store.id)), [admin])
        self.assertEqual(list(repair_staff_for(world.store)), [repair])


class RatingsContractTests(TestCase):
    def test_every_drink_reads_as_unrated_until_the_rating_table_exists(self):
        self.assertEqual(
            get_ratings_for(drink_ids=["d1"]), {"d1": {"averageRating": None, "ratingCount": 0, "userRating": None}}
        )
        self.assertEqual(get_ratings_for(), {})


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
