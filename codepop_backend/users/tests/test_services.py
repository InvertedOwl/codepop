"""Service tests for the users app, one class per LLD function."""

import uuid
from datetime import time, timedelta
from decimal import Decimal
from unittest import mock

from django.conf import settings
from django.test import TestCase
from django.utils import timezone

from common.errors import Conflict, InvalidInput, NotFound, NotPermitted
from common.models import AuditLog, SyncOutbox, SyncTombstone
from common.testing import make_store, make_user, make_world
from orders import services as orders_services
from orders.models import Order
from users import keys, roles, services
from users.models import (
    FavoriteDrink,
    Node,
    Preference,
    Rating,
    Region,
    StaffAssignment,
    Store,
    StoreHours,
    SupplyHub,
    User,
)
from users.tests.factories import make_hub, make_key_pair, make_public_key, make_rating, sign_as

COMPLAINT = "chatbot.services.open_rating_complaint"
AUDIT = "common.events.audit"


class RateDrinkTests(TestCase):
    """LLD RateDrink."""

    def setUp(self):
        self.world = make_world()
        self.alice = make_user(self.world.store, "alice")
        self.coke = self.world.drinks["dirty_coke"]
        self.sprite = self.world.drinks["cherry_sprite"]
        self.order = self.place_order(self.alice, [(self.coke.id, 1)])

    def place_order(self, user, items):
        return orders_services.create_order(
            user, store_id=self.world.store.id, items=items, start_method="start_button"
        )

    def rate(self, stars=4, *, caller=None, drink=None, order=None, comment=None):
        return services.rate_drink(
            caller or self.alice,
            drink_id=(drink or self.coke).id,
            order_id=(order or self.order).id,
            rating=stars,
            comment=comment,
        )

    # --- happy path -------------------------------------------------------
    def test_saves_a_rating_for_a_drink_in_the_users_order(self):
        rating, ticket_id = self.rate(4, comment="Great")
        self.assertEqual((rating.user, rating.drink, rating.order_id), (self.alice, self.coke, self.order.id))
        self.assertEqual((rating.rating, rating.comment), (4, "Great"))
        self.assertIsNone(ticket_id)
        self.assertEqual(Rating.objects.count(), 1)

    def test_rating_the_same_drink_again_updates_the_rating(self):
        first, _ = self.rate(5, comment="Great")
        later_order = self.place_order(self.alice, [(self.coke.id, 2)])
        second, _ = self.rate(3, order=later_order)
        self.assertEqual(Rating.objects.count(), 1)
        self.assertEqual(second.id, first.id)
        second.refresh_from_db()
        self.assertEqual((second.rating, second.comment, second.order_id), (3, None, later_order.id))

    def test_a_blank_comment_is_saved_as_none(self):
        rating, _ = self.rate(4, comment="   ")
        self.assertIsNone(rating.comment)

    # --- complaints (steps 3-4, through Peter's contract) ------------------
    def test_two_stars_or_fewer_opens_a_complaint_and_returns_its_ticket(self):
        ticket = uuid.uuid4()
        with mock.patch(COMPLAINT, return_value=ticket) as complaint:
            rating, ticket_id = self.rate(2, comment="Flat")
        complaint.assert_called_once_with(rating, "Flat")
        self.assertEqual(ticket_id, ticket)

    def test_one_star_opens_a_complaint(self):
        with mock.patch(COMPLAINT, return_value=None) as complaint:
            self.rate(1)
        complaint.assert_called_once()

    def test_three_stars_or_more_opens_no_complaint(self):
        with mock.patch(COMPLAINT) as complaint:
            self.rate(3)
        complaint.assert_not_called()

    # --- LLD Errors ---------------------------------------------------------
    def test_order_of_another_user_is_refused(self):
        bob = make_user(self.world.store, "bob")
        bobs_order = self.place_order(bob, [(self.coke.id, 1)])
        with self.assertRaises(NotFound) as err:
            self.rate(order=bobs_order)
        self.assertEqual(err.exception.code, "order_not_found")
        self.assertFalse(Rating.objects.exists())

    def test_unknown_order_is_refused(self):
        with self.assertRaises(NotFound) as err:
            services.rate_drink(self.alice, drink_id=self.coke.id, order_id=uuid.uuid4(), rating=4)
        self.assertEqual(err.exception.code, "order_not_found")

    def test_drink_not_in_the_order_is_refused(self):
        with self.assertRaises(InvalidInput) as err:
            self.rate(drink=self.sprite)
        self.assertEqual(err.exception.code, "drink_not_in_order")
        self.assertFalse(Rating.objects.exists())

    def test_rating_out_of_range_is_refused(self):
        for stars in (-1, 0, 6):
            with self.subTest(stars=stars):
                with self.assertRaises(InvalidInput) as err:
                    self.rate(stars)
                self.assertEqual(err.exception.code, "rating_out_of_range")
        self.assertFalse(Rating.objects.exists())

    # --- Permissions: the user themselves only -----------------------------
    def test_a_guest_cannot_rate(self):
        with self.assertRaises(NotPermitted) as err:
            services.rate_drink(None, drink_id=self.coke.id, order_id=self.order.id, rating=4)
        self.assertEqual(err.exception.code, "sign_in_required")

    def test_store_staff_cannot_rate_a_customers_order(self):
        manager = make_user(self.world.store, "manny", role=roles.MANAGER)
        StaffAssignment(user=manager, store=self.world.store).save()
        with self.assertRaises(NotFound):
            self.rate(caller=manager)
        self.assertFalse(Rating.objects.exists())


class EditUserTests(TestCase):
    """LLD EditUser."""

    def setUp(self):
        self.world = make_world(stocked=False)
        self.store = self.world.store
        self.other_store = make_store("Ogden")
        self.region = self.store.region
        self.alice = make_user(self.store, "alice")
        self.admin = self.staff("adam", roles.ADMIN)
        self.super = make_user(self.store, "sue", role=roles.SUPER_ADMIN)

    def staff(self, username, role, store=None):
        user = make_user(store or self.store, username, role=role)
        StaffAssignment(user=user, store=store or self.store).save()
        return user

    def edit(self, caller, user=None, **changes):
        return services.edit_user(caller, (user or self.alice).id, **changes)

    def assert_refused(self, error, code, caller, user=None, **changes):
        with self.assertRaises(error) as err:
            self.edit(caller, user, **changes)
        self.assertEqual(err.exception.code, code)

    # --- the user themselves -------------------------------------------------
    def test_a_user_changes_their_own_username_password_and_opt_ins(self):
        new_password = "An0ther-Secret-pass!"
        self.edit(self.alice, username="alice2", password=new_password, notifications_opt_in=True, location_opt_in=True)
        user = User.objects.get(id=self.alice.id)
        self.assertEqual(user.username, "alice2")
        self.assertTrue(user.check_password(new_password))
        self.assertTrue(user.notifications_opt_in and user.location_opt_in)

    def test_a_new_email_is_re_encrypted_and_must_be_confirmed_again(self):
        self.alice.email_confirmed_at = timezone.now()
        self.alice.save(update_fields=["email_confirmed_at"])
        self.edit(self.alice, email="new@example.com")
        user = User.objects.get(id=self.alice.id)
        self.assertEqual(user.email, "new@example.com")
        self.assertEqual(User.objects.get(email_hash=user.email_hash), user)
        self.assertIsNone(user.email_confirmed_at)

    def test_preferences_are_replaced_with_the_new_list(self):
        vanilla, cherry = self.world.ingredients["vanilla"], self.world.ingredients["cherry"]
        Preference(user=self.alice, ingredient=vanilla, preference_type="like").save()
        self.edit(self.alice, preferences=[(cherry.id, "dislike")])
        self.assertEqual(
            list(self.alice.preferences.values_list("ingredient_id", "preference_type")), [(cherry.id, "dislike")]
        )

    def test_a_removed_preference_leaves_a_sync_tombstone(self):
        vanilla, cherry = self.world.ingredients["vanilla"], self.world.ingredients["cherry"]
        old = Preference(user=self.alice, ingredient=vanilla, preference_type="like")
        old.save()
        self.edit(self.alice, preferences=[(cherry.id, "dislike")])
        self.assertTrue(SyncTombstone.objects.filter(entity_type="preference", entity_id=old.id).exists())

    def test_a_user_cannot_change_their_own_role(self):
        code = "role_change_not_permitted"
        self.assert_refused(NotPermitted, code, self.alice, role=roles.MANAGER, store_ids=[self.store.id])
        self.assert_refused(NotPermitted, code, self.super, self.super, role=roles.ACCOUNT_USER)

    # --- an admin for the user's store ----------------------------------------
    def test_an_admin_edits_an_account_at_their_store_and_it_is_audited(self):
        with mock.patch(AUDIT) as audit:
            self.edit(self.admin, username="alice_b", email="ab@example.com")
        self.assertEqual(User.objects.get(id=self.alice.id).username, "alice_b")
        audit.assert_called_once()
        actor, action, target, details = audit.call_args.args
        self.assertEqual((actor, action, target), (self.admin, "edit_user", self.alice))
        self.assertEqual(details["changes"]["username"], ["alice", "alice_b"])
        self.assertNotIn("ab@example.com", str(details))  # personal data stays out of the log

    def test_an_admin_cannot_change_someone_elses_opt_ins(self):
        self.assert_refused(NotPermitted, "opt_in_self_only", self.admin, notifications_opt_in=True)

    def test_an_admin_cannot_edit_an_account_from_another_store(self):
        carol = make_user(self.other_store, "carol")
        self.assert_refused(NotPermitted, "not_permitted", self.admin, carol, username="carol2")

    def test_an_admin_cannot_edit_admin_super_admin_or_logistics_accounts(self):
        targets = [
            self.staff("ada", roles.ADMIN),
            self.super,
            make_user(self.store, "lou", role=roles.LOGISTICS_MANAGER, region=self.region),
        ]
        for target in targets:
            with self.subTest(role=target.role):
                self.assert_refused(NotPermitted, "not_permitted", self.admin, target, username="changed")

    def test_an_admin_can_make_a_user_a_manager_at_their_store(self):
        self.edit(self.admin, role=roles.MANAGER, store_ids=[self.store.id])
        user = User.objects.get(id=self.alice.id)
        self.assertEqual(user.role, roles.MANAGER)
        self.assertEqual(list(user.staff_assignments.values_list("store_id", flat=True)), [self.store.id])

    def test_an_admin_cannot_grant_other_roles_or_other_stores(self):
        for role, changes in [
            (roles.ADMIN, {"store_ids": [self.store.id]}),
            (roles.SUPER_ADMIN, {}),
            (roles.REPAIR_STAFF, {"store_ids": [self.store.id]}),
            (roles.LOGISTICS_MANAGER, {"region_id": self.region.id}),
            (roles.MANAGER, {"store_ids": [self.other_store.id]}),
        ]:
            with self.subTest(role=role):
                self.assert_refused(NotPermitted, "not_permitted", self.admin, role=role, **changes)
        self.assertEqual(User.objects.get(id=self.alice.id).role, roles.ACCOUNT_USER)

    # --- everyone else ---------------------------------------------------------
    def test_a_customer_cannot_edit_another_user(self):
        bob = make_user(self.store, "bob")
        self.assert_refused(NotPermitted, "not_permitted", bob, username="mine")

    def test_a_guest_cannot_edit(self):
        with self.assertRaises(NotPermitted) as err:
            services.edit_user(None, self.alice.id, username="x")
        self.assertEqual(err.exception.code, "sign_in_required")

    # --- a super_admin changing roles (step 4) ----------------------------------
    def test_a_role_change_replaces_the_accounts_scope(self):
        manager = self.staff("manny", roles.MANAGER)
        self.edit(self.super, manager, role=roles.LOGISTICS_MANAGER, region_id=self.region.id)
        manager.refresh_from_db()
        self.assertEqual((manager.role, manager.region_id), (roles.LOGISTICS_MANAGER, self.region.id))
        self.assertFalse(manager.staff_assignments.exists())

    def test_changing_to_account_user_clears_stores_and_region(self):
        lou = make_user(self.store, "lou", role=roles.LOGISTICS_MANAGER, region=self.region)
        manny = self.staff("manny", roles.MANAGER)
        for user in (lou, manny):
            self.edit(self.super, user, role=roles.ACCOUNT_USER)
            user.refresh_from_db()
            self.assertEqual((user.role, user.region_id), (roles.ACCOUNT_USER, None))
            self.assertFalse(user.staff_assignments.exists())

    def test_role_changes_are_audited_with_before_and_after(self):
        with mock.patch(AUDIT) as audit:
            self.edit(self.super, role=roles.REPAIR_STAFF, store_ids=[self.store.id, self.other_store.id])
        details = audit.call_args.args[3]
        self.assertEqual(details["changes"]["role"], [roles.ACCOUNT_USER, roles.REPAIR_STAFF])

    def test_a_role_without_the_scope_it_needs_is_refused_and_nothing_changes(self):
        self.assert_refused(InvalidInput, "stores_required", self.super, role=roles.MANAGER, username="half_done")
        user = User.objects.get(id=self.alice.id)
        self.assertEqual((user.role, user.username), (roles.ACCOUNT_USER, "alice"))

    # --- LLD Errors ------------------------------------------------------------
    def test_user_not_found(self):
        with self.assertRaises(NotFound) as err:
            services.edit_user(self.super, uuid.uuid4(), username="x")
        self.assertEqual(err.exception.code, "user_not_found")

    def test_a_deleted_user_is_not_found(self):
        self.alice.deleted_at = timezone.now()
        self.alice.name = self.alice.email = self.alice.email_hash = None
        self.alice.save()
        self.assert_refused(NotFound, "user_not_found", self.super, username="x")

    def test_username_already_in_use(self):
        make_user(self.store, "bob")
        self.assert_refused(Conflict, "username_taken", self.alice, username="BOB")
        self.edit(self.alice, username="alice")  # keeping your own username is fine

    def test_email_already_in_use(self):
        make_user(self.store, "bob")
        self.assert_refused(Conflict, "email_taken", self.alice, email="BOB@example.com")

    def test_invalid_role(self):
        self.assert_refused(InvalidInput, "role_invalid", self.super, role="pirate")

    def test_weak_password(self):
        self.assert_refused(InvalidInput, "weak_password", self.alice, password="123")

    def test_a_failed_edit_saves_nothing(self):
        bad_preferences = [(uuid.uuid4(), "like")]
        self.assert_refused(
            InvalidInput, "ingredient_not_found", self.alice, username="alice_x", preferences=bad_preferences
        )
        self.assertEqual(User.objects.get(id=self.alice.id).username, "alice")

    def test_a_role_change_signs_the_user_out(self):
        before = timezone.now() - timedelta(hours=1)
        User.objects.filter(id=self.alice.id).update(tokens_valid_after=before)
        self.edit(self.super, role=roles.MANAGER, store_ids=[self.store.id])
        self.assertGreater(User.objects.get(id=self.alice.id).tokens_valid_after, before)

    def test_stores_without_a_role_change_are_refused(self):
        manny = self.staff("manny", roles.MANAGER)
        self.assert_refused(InvalidInput, "role_required", self.super, manny, store_ids=[self.other_store.id])

    # --- name (CreateUserAccount's rule: required, 1 to 150 characters) ----------
    def test_a_user_changes_their_own_name(self):
        self.edit(self.alice, name="  Alice Anders  ")
        self.assertEqual(User.objects.get(id=self.alice.id).name, "Alice Anders")

    def test_an_admin_changes_a_name_and_the_log_leaves_it_out(self):
        with mock.patch(AUDIT) as audit:
            self.edit(self.admin, name="Alice Anders")
        self.assertEqual(User.objects.get(id=self.alice.id).name, "Alice Anders")
        details = audit.call_args.args[3]
        self.assertEqual(details["changes"]["name"], "changed")
        self.assertNotIn("Anders", str(details))

    def test_a_name_must_be_1_to_150_characters(self):
        for name in ("   ", "x" * 151):
            with self.subTest(length=len(name)):
                self.assert_refused(InvalidInput, "name_invalid", self.alice, name=name)
        self.assertEqual(User.objects.get(id=self.alice.id).name, "Alice")

    # --- home store follows a single-store role (CreateUserAccount step 4) ------
    def test_a_new_manager_or_admin_gets_their_store_as_home_store(self):
        for username, role in (("mia", roles.MANAGER), ("abe", roles.ADMIN)):
            with self.subTest(role=role):
                user = make_user(self.store, username)
                self.edit(self.super, user, role=role, store_ids=[self.other_store.id])
                self.assertEqual(User.objects.get(id=user.id).home_store, self.other_store)

    def test_repair_staff_with_one_store_get_it_as_home_store(self):
        self.edit(self.super, role=roles.REPAIR_STAFF, store_ids=[self.other_store.id])
        self.assertEqual(User.objects.get(id=self.alice.id).home_store, self.other_store)

    def test_several_stores_or_none_keep_the_home_store(self):
        self.edit(self.super, role=roles.REPAIR_STAFF, store_ids=[self.store.id, self.other_store.id])
        self.assertEqual(User.objects.get(id=self.alice.id).home_store, self.store)
        manny = self.staff("manny", roles.MANAGER, store=self.other_store)
        self.edit(self.super, manny, role=roles.ACCOUNT_USER)
        self.assertEqual(User.objects.get(id=manny.id).home_store, self.other_store)

    def test_a_home_store_change_is_audited(self):
        with mock.patch(AUDIT) as audit:
            self.edit(self.super, role=roles.MANAGER, store_ids=[self.other_store.id])
        details = audit.call_args.args[3]
        self.assertEqual(details["changes"]["homeStoreId"], [str(self.store.id), str(self.other_store.id)])

    def test_after_the_move_the_new_stores_admin_manages_the_account(self):
        other_admin = self.staff("odie", roles.ADMIN, store=self.other_store)
        self.edit(self.super, role=roles.MANAGER, store_ids=[self.other_store.id])
        self.edit(other_admin, name="Alice Ogden")  # allowed now
        self.assert_refused(NotPermitted, "not_permitted", self.admin, name="Alice Logan")  # old store's admin


class UpdateStaffAssignmentsTests(TestCase):
    """LLD UpdateStaffAssignments (and the staff scope table it enforces)."""

    def setUp(self):
        world = make_world(stocked=False)
        self.logan = world.store
        self.ogden = make_store("Ogden")
        self.provo = make_store("Provo")
        self.closed = make_store("Closed")
        Store.objects.filter(id=self.closed.id).update(is_active=False)
        self.region_c = self.logan.region
        self.region_f = Region(name="F")
        self.region_f.save()
        self.super = make_user(self.logan, "sue", role=roles.SUPER_ADMIN)
        self.manny = self.staff("manny", roles.MANAGER, [self.logan])
        self.rita = self.staff("rita", roles.REPAIR_STAFF, [self.logan, self.ogden])
        self.lou = make_user(self.logan, "lou", role=roles.LOGISTICS_MANAGER, region=self.region_c)
        self.alice = make_user(self.logan, "alice")

    def staff(self, username, role, stores):
        user = make_user(stores[0], username, role=role)
        for store in stores:
            StaffAssignment(user=user, store=store).save()
        return user

    def update(self, user, caller=None, **scope):
        return services.update_staff_assignments(caller or self.super, user.id, **scope)

    def stores_of(self, user):
        return set(StaffAssignment.objects.filter(user=user).values_list("store_id", flat=True))

    def assert_refused(self, error, code, user, caller=None, **scope):
        before = self.stores_of(user)
        with self.assertRaises(error) as err:
            self.update(user, caller, **scope)
        self.assertEqual(err.exception.code, code)
        self.assertEqual(self.stores_of(user), before)  # nothing changed

    # --- behavior --------------------------------------------------------------
    def test_a_manager_moves_to_another_store(self):
        result = self.update(self.manny, store_ids=[self.ogden.id])
        self.assertEqual(result, {"storeIds": [self.ogden.id], "regionId": None})
        self.assertEqual(self.stores_of(self.manny), {self.ogden.id})

    def test_a_single_store_becomes_the_home_store(self):
        self.update(self.manny, store_ids=[self.ogden.id])
        self.assertEqual(User.objects.get(id=self.manny.id).home_store, self.ogden)

    def test_repair_staff_get_exactly_the_new_list(self):
        result = self.update(self.rita, store_ids=[self.ogden.id, self.provo.id])
        self.assertEqual(self.stores_of(self.rita), {self.ogden.id, self.provo.id})
        self.assertEqual(set(result["storeIds"]), {self.ogden.id, self.provo.id})
        self.assertEqual(User.objects.get(id=self.rita.id).home_store, self.logan)  # several stores: unchanged

    def test_a_logistics_manager_moves_to_another_region(self):
        result = self.update(self.lou, region_id=self.region_f.id)
        self.assertEqual(result, {"storeIds": [], "regionId": self.region_f.id})
        self.assertEqual(User.objects.get(id=self.lou.id).region, self.region_f)

    def test_the_users_login_tokens_are_revoked(self):
        old = timezone.now() - timedelta(hours=1)
        User.objects.filter(id=self.manny.id).update(tokens_valid_after=old)
        self.update(self.manny, store_ids=[self.ogden.id])
        self.assertGreater(User.objects.get(id=self.manny.id).tokens_valid_after, old)

    def test_the_change_is_audited_with_before_and_after(self):
        with mock.patch(AUDIT) as audit:
            self.update(self.manny, store_ids=[self.ogden.id])
        actor, action, target, details = audit.call_args.args
        self.assertEqual((actor, action, target), (self.super, "update_staff_assignments", self.manny))
        self.assertEqual(details["changes"]["storeIds"], [[str(self.logan.id)], [str(self.ogden.id)]])

    # --- staff scope table -------------------------------------------------------
    def test_managers_and_admins_have_exactly_one_store(self):
        admin = self.staff("adam", roles.ADMIN, [self.logan])
        for user in (self.manny, admin):
            with self.subTest(role=user.role):
                self.assert_refused(InvalidInput, "one_store_required", user, store_ids=[self.logan.id, self.ogden.id])
                self.assert_refused(InvalidInput, "stores_required", user, store_ids=[])

    def test_store_roles_take_no_region(self):
        self.assert_refused(
            InvalidInput, "region_not_allowed", self.manny, store_ids=[self.ogden.id], region_id=self.region_c.id
        )

    def test_logistics_managers_need_a_region_and_take_no_stores(self):
        self.assert_refused(InvalidInput, "region_required", self.lou)
        self.assert_refused(InvalidInput, "stores_not_allowed", self.lou, store_ids=[self.logan.id])

    def test_customers_and_super_admins_take_neither(self):
        self.assert_refused(InvalidInput, "stores_not_allowed", self.alice, store_ids=[self.logan.id])
        self.assert_refused(InvalidInput, "region_not_allowed", self.super, region_id=self.region_c.id)

    # --- LLD Errors ---------------------------------------------------------------
    def test_user_not_found(self):
        with self.assertRaises(NotFound) as err:
            services.update_staff_assignments(self.super, uuid.uuid4(), store_ids=[self.logan.id])
        self.assertEqual(err.exception.code, "user_not_found")

    def test_store_not_found(self):
        self.assert_refused(InvalidInput, "store_not_found", self.manny, store_ids=[uuid.uuid4()])

    def test_region_not_found(self):
        self.assert_refused(InvalidInput, "region_not_found", self.lou, region_id=uuid.uuid4())

    def test_store_inactive(self):
        self.assert_refused(InvalidInput, "store_inactive", self.manny, store_ids=[self.closed.id])

    def test_only_a_super_admin_may_call_it(self):
        admin = self.staff("adam", roles.ADMIN, [self.logan])
        for caller in (admin, self.manny, self.alice):
            with self.subTest(role=caller.role):
                self.assert_refused(NotPermitted, "not_permitted", self.manny, caller, store_ids=[self.ogden.id])
        with self.assertRaises(NotPermitted) as err:
            services.update_staff_assignments(None, self.manny.id, store_ids=[self.ogden.id])
        self.assertEqual(err.exception.code, "sign_in_required")


class StaffScopeOnCreateTests(TestCase):
    """CreateUserAccount uses the same scope table: a manager has exactly one store."""

    def test_a_manager_with_two_stores_is_refused(self):
        world = make_world(stocked=False)
        ogden = make_store("Ogden")
        sue = make_user(world.store, "sue", role=roles.SUPER_ADMIN)
        with self.assertRaises(InvalidInput) as err:
            services.create_user_account(
                sue,
                name="Two Stores",
                username="two",
                password="Sup3r-Secret-pass!",
                email="two@example.com",
                role=roles.MANAGER,
                store_ids=[world.store.id, ogden.id],
            )
        self.assertEqual(err.exception.code, "one_store_required")


class SetUserFrozenTests(TestCase):
    """LLD SetUserFrozen."""

    def setUp(self):
        self.world = make_world(stocked=False)
        self.store = self.world.store
        self.other_store = make_store("Ogden")
        self.alice = make_user(self.store, "alice")
        self.admin = make_user(self.store, "adam", role=roles.ADMIN)
        StaffAssignment(user=self.admin, store=self.store).save()
        self.super = make_user(self.store, "sue", role=roles.SUPER_ADMIN)

    def freeze(self, caller, user=None, frozen=True):
        return services.set_user_frozen(caller, (user or self.alice).id, frozen)

    def assert_refused(self, error, code, caller, user=None, frozen=True):
        with self.assertRaises(error) as err:
            self.freeze(caller, user, frozen)
        self.assertEqual(err.exception.code, code)

    def reload(self, user=None):
        return User.objects.get(id=(user or self.alice).id)

    # --- step 2 ------------------------------------------------------------------
    def test_an_admin_freezes_a_user_at_their_store_and_their_tokens_are_revoked(self):
        before = timezone.now()
        self.assertIs(self.freeze(self.admin), True)
        user = self.reload()
        self.assertTrue(user.is_frozen)
        self.assertGreaterEqual(user.tokens_valid_after, before)

    def test_unfreezing_clears_the_flag_and_leaves_tokens_alone(self):
        self.freeze(self.admin)
        revoked_at = self.reload().tokens_valid_after
        self.freeze(self.super, frozen=False)
        user = self.reload()
        self.assertFalse(user.is_frozen)
        self.assertEqual(user.tokens_valid_after, revoked_at)

    def test_freezing_twice_keeps_the_account_frozen(self):
        self.freeze(self.admin)
        self.assertIs(self.freeze(self.admin), True)
        self.assertTrue(self.reload().is_frozen)

    # --- step 4 ------------------------------------------------------------------
    def test_a_change_is_audited_with_the_new_state(self):
        with mock.patch(AUDIT) as audit:
            self.freeze(self.admin)
        audit.assert_called_once_with(self.admin, "set_user_frozen", self.alice, {"frozen": True})

    def test_the_audit_entry_names_the_user_table(self):
        self.freeze(self.admin)
        entry = AuditLog.objects.get(action="set_user_frozen")
        self.assertEqual((entry.entity_type, entry.entity_id), ("userTable", self.alice.id))

    def test_no_change_writes_no_audit_entry(self):
        with mock.patch(AUDIT) as audit:
            self.freeze(self.admin, frozen=False)
        audit.assert_not_called()

    # --- permissions ---------------------------------------------------------------
    def test_a_super_admin_freezes_any_account(self):
        other_admin = make_user(self.other_store, "ada", role=roles.ADMIN)
        StaffAssignment(user=other_admin, store=self.other_store).save()
        self.freeze(self.super, other_admin)
        self.assertTrue(self.reload(other_admin).is_frozen)

    def test_an_admin_from_another_store_is_refused(self):
        carol = make_user(self.other_store, "carol")
        self.assert_refused(NotPermitted, "not_permitted", self.admin, carol)
        self.assertFalse(self.reload(carol).is_frozen)

    def test_an_admin_cannot_freeze_admin_super_admin_or_logistics_accounts(self):
        # Same limit as EditUser: those go to a super admin through an appeal.
        other_admin = make_user(self.store, "ada", role=roles.ADMIN)
        StaffAssignment(user=other_admin, store=self.store).save()
        logistics = make_user(self.store, "lou", role=roles.LOGISTICS_MANAGER, region=self.store.region)
        for target in (other_admin, self.super, logistics):
            with self.subTest(role=target.role):
                self.assert_refused(NotPermitted, "not_permitted", self.admin, target)

    def test_customers_and_managers_cannot_freeze_anyone_even_themselves(self):
        manny = make_user(self.store, "manny", role=roles.MANAGER)
        StaffAssignment(user=manny, store=self.store).save()
        bob = make_user(self.store, "bob")
        self.assert_refused(NotPermitted, "not_permitted", bob)
        self.assert_refused(NotPermitted, "not_permitted", manny)
        self.assert_refused(NotPermitted, "not_permitted", self.alice, frozen=False)

    def test_a_super_admin_cannot_freeze_themselves(self):
        self.assert_refused(NotPermitted, "freeze_self_not_permitted", self.super, self.super)

    def test_a_guest_cannot_freeze(self):
        self.assert_refused(NotPermitted, "sign_in_required", None)

    # --- errors --------------------------------------------------------------------
    def test_user_not_found(self):
        with self.assertRaises(NotFound) as err:
            services.set_user_frozen(self.super, uuid.uuid4(), True)
        self.assertEqual(err.exception.code, "user_not_found")

    def test_a_deleted_user_is_not_found(self):
        services.delete_user(self.super, self.alice.id)
        self.assert_refused(NotFound, "user_not_found", self.super)


class DeleteUserTests(TestCase):
    """LLD DeleteUser: anonymize the account, never hard-delete it."""

    def setUp(self):
        self.world = make_world()
        self.store = self.world.store
        self.other_store = make_store("Ogden")
        self.alice = make_user(self.store, "alice")
        self.admin = make_user(self.store, "adam", role=roles.ADMIN)
        StaffAssignment(user=self.admin, store=self.store).save()
        self.super = make_user(self.store, "sue", role=roles.SUPER_ADMIN)

    def delete(self, caller, user=None):
        return services.delete_user(caller, (user or self.alice).id)

    def assert_refused(self, error, code, caller, user=None):
        with self.assertRaises(error) as err:
            self.delete(caller, user)
        self.assertEqual(err.exception.code, code)

    def reload(self, user=None):
        return User.objects.get(id=(user or self.alice).id)

    # --- step 2: the row is anonymized, not deleted ----------------------------
    def test_a_user_deletes_their_own_account_and_it_is_anonymized(self):
        self.alice.email_confirmed_at = timezone.now()
        self.alice.save(update_fields=["email_confirmed_at"])
        before = timezone.now()
        self.assertIs(self.delete(self.alice), True)
        user = self.reload()
        self.assertGreaterEqual(user.deleted_at, before)
        self.assertEqual(user.username, f"deleted-{user.id}")
        self.assertIsNone(user.name)
        self.assertIsNone(user.email)
        self.assertIsNone(user.email_hash)
        self.assertIsNone(user.email_confirmed_at)
        self.assertFalse(user.has_usable_password())
        self.assertGreaterEqual(user.tokens_valid_after, before)

    def test_the_old_username_and_email_can_be_used_again(self):
        self.delete(self.alice)
        services.create_user_account(
            None,
            name="New Alice",
            username="alice",
            password="Sup3r-Secret-pass!",
            email="alice@example.com",
            agreement_version=settings.ACCOUNT_AGREEMENT_VERSION,
        )
        self.assertEqual(User.objects.filter(deleted_at__isnull=True, username="alice").count(), 1)

    # --- step 3: the user's own rows -------------------------------------------
    def test_preferences_favorites_and_staff_assignments_are_removed(self):
        vanilla = self.world.ingredients["vanilla"]
        coke = self.world.drinks["dirty_coke"]
        Preference(user=self.admin, ingredient=vanilla, preference_type="like").save()
        FavoriteDrink(user=self.admin, drink=coke).save()
        self.delete(self.super, self.admin)
        self.assertFalse(Preference.objects.filter(user=self.admin).exists())
        self.assertFalse(FavoriteDrink.objects.filter(user=self.admin).exists())
        self.assertFalse(StaffAssignment.objects.filter(user=self.admin).exists())

    def test_removed_rows_go_through_delete_synced(self):
        Preference(user=self.alice, ingredient=self.world.ingredients["vanilla"], preference_type="like").save()
        FavoriteDrink(user=self.alice, drink=self.world.drinks["dirty_coke"]).save()
        with mock.patch("users.services.delete_synced", wraps=services.delete_synced) as delete_synced:
            self.delete(self.alice)
        deleted = sorted(type(call.args[0]).__name__ for call in delete_synced.call_args_list)
        self.assertEqual(deleted, ["FavoriteDrink", "Preference"])

    def test_rating_comments_are_cleared_but_the_ratings_stay(self):
        rating = make_rating(self.alice, self.world.drinks["dirty_coke"], 2, comment="Too sweet, Alice here")
        self.delete(self.alice)
        rating.refresh_from_db()
        self.assertIsNone(rating.comment)
        self.assertEqual((rating.user_id, rating.rating), (self.alice.id, 2))

    def test_orders_still_point_at_the_anonymized_user(self):
        order = orders_services.create_order(
            self.alice,
            store_id=self.store.id,
            items=[(self.world.drinks["dirty_coke"].id, 1)],
            start_method="start_button",
        )
        self.delete(self.alice)
        self.assertEqual(Order.objects.get(id=order.id).user_id, self.alice.id)

    def test_other_users_rows_are_untouched(self):
        Preference(user=self.admin, ingredient=self.world.ingredients["vanilla"], preference_type="like").save()
        rating = make_rating(self.admin, self.world.drinks["dirty_coke"], 4, comment="Great")
        self.delete(self.alice)
        self.assertTrue(Preference.objects.filter(user=self.admin).exists())
        rating.refresh_from_db()
        self.assertEqual(rating.comment, "Great")
        self.assertEqual(self.reload(self.admin).username, "adam")

    # --- step 5: audit -----------------------------------------------------------
    def test_the_deletion_is_audited_without_personal_data(self):
        with mock.patch(AUDIT) as audit:
            self.delete(self.admin)
        audit.assert_called_once()
        actor, action, target = audit.call_args.args[:3]
        self.assertEqual((actor, action, target), (self.admin, "delete_user", self.alice))
        self.assertNotIn("alice", str(audit.call_args.args[3:] + tuple(audit.call_args.kwargs.values())).lower())

    # --- permissions -------------------------------------------------------------
    def test_an_admin_for_the_users_store_and_a_super_admin_may_delete(self):
        bob = make_user(self.store, "bob")
        self.delete(self.admin)
        self.delete(self.super, bob)
        self.assertIsNotNone(self.reload().deleted_at)
        self.assertIsNotNone(self.reload(bob).deleted_at)

    def test_an_admin_from_another_store_is_refused(self):
        carol = make_user(self.other_store, "carol")
        self.assert_refused(NotPermitted, "not_permitted", self.admin, carol)
        self.assertIsNone(self.reload(carol).deleted_at)

    def test_an_admin_cannot_delete_admin_super_admin_or_logistics_accounts(self):
        # Same limit as EditUser: those accounts go to a super admin through an appeal.
        other_admin = make_user(self.store, "ada", role=roles.ADMIN)
        StaffAssignment(user=other_admin, store=self.store).save()
        logistics = make_user(self.store, "lou", role=roles.LOGISTICS_MANAGER, region=self.store.region)
        for target in (other_admin, self.super, logistics):
            with self.subTest(role=target.role):
                self.assert_refused(NotPermitted, "not_permitted", self.admin, target)

    def test_a_customer_or_manager_cannot_delete_someone_else(self):
        manny = make_user(self.store, "manny", role=roles.MANAGER)
        StaffAssignment(user=manny, store=self.store).save()
        bob = make_user(self.store, "bob")
        self.assert_refused(NotPermitted, "not_permitted", bob)
        self.assert_refused(NotPermitted, "not_permitted", manny)
        self.assertIsNone(self.reload().deleted_at)

    def test_a_guest_cannot_delete(self):
        self.assert_refused(NotPermitted, "sign_in_required", None)

    # --- errors ----------------------------------------------------------------------
    def test_user_not_found(self):
        with self.assertRaises(NotFound) as err:
            services.delete_user(self.super, uuid.uuid4())
        self.assertEqual(err.exception.code, "user_not_found")

    def test_user_already_deleted(self):
        self.delete(self.super)
        self.assert_refused(Conflict, "user_already_deleted", self.super)

    def test_a_failed_delete_changes_nothing(self):
        Preference(user=self.alice, ingredient=self.world.ingredients["vanilla"], preference_type="like").save()
        with mock.patch(AUDIT, side_effect=RuntimeError("audit down")), self.assertRaises(RuntimeError):
            self.delete(self.alice)
        self.assertEqual(self.reload().username, "alice")
        self.assertTrue(Preference.objects.filter(user=self.alice).exists())


class RemoveFavoriteDrinkTests(TestCase):
    """LLD RemoveFavoriteDrink."""

    def setUp(self):
        self.world = make_world(stocked=False)
        self.alice = make_user(self.world.store, "alice")
        self.drink = self.world.drinks["dirty_coke"]

    def test_the_favorite_is_removed_and_leaves_a_sync_tombstone(self):
        services.add_favorite_drink(self.alice, self.drink.id)
        favorite = FavoriteDrink.objects.get(user=self.alice, drink=self.drink)
        self.assertTrue(services.remove_favorite_drink(self.alice, self.drink.id))
        self.assertFalse(FavoriteDrink.objects.filter(id=favorite.id).exists())
        self.assertTrue(SyncTombstone.objects.filter(entity_type="favoriteDrink", entity_id=favorite.id).exists())

    def test_removing_a_drink_that_is_not_a_favorite_is_not_an_error(self):
        self.assertTrue(services.remove_favorite_drink(self.alice, self.drink.id))


class RequestUserInfoTests(TestCase):
    """LLD RequestUserInfo: the user themselves, an admin for the user's store, or a super_admin."""

    def setUp(self):
        self.world = make_world(stocked=False)
        self.store = self.world.store
        self.ogden = make_store("Ogden", self.world.region, lat="41.22", lng="-111.97")
        self.alice = make_user(self.store, "alice")
        self.admin = make_user(self.store, "ada", role=roles.ADMIN)
        StaffAssignment(user=self.admin, store=self.store).save()
        self.root = make_user(self.ogden, "root", role=roles.SUPER_ADMIN)

    def read(self, caller, user=None):
        return services.request_user_info(caller, (user or self.alice).id)

    def assert_refused(self, error, code, caller, user=None):
        with self.assertRaises(error) as ctx:
            self.read(caller, user)
        self.assertEqual(ctx.exception.code, code)

    def test_a_user_reads_their_own_account(self):
        self.assertEqual(self.read(self.alice), self.alice)

    def test_an_admin_reads_accounts_whose_home_store_is_theirs(self):
        manager = make_user(self.store, "max", role=roles.MANAGER)
        self.assertEqual(self.read(self.admin), self.alice)
        self.assertEqual(self.read(self.admin, manager), manager)

    def test_a_super_admin_reads_any_account(self):
        self.assertEqual(self.read(self.root), self.alice)

    def test_an_admin_for_another_store_is_not_permitted(self):
        olga = make_user(self.ogden, "olga")
        self.assert_refused(NotPermitted, "not_permitted", self.admin, olga)

    def test_customers_and_other_staff_cannot_read_someone_else(self):
        manager = make_user(self.store, "max", role=roles.MANAGER)
        StaffAssignment(user=manager, store=self.store).save()
        bob = make_user(self.store, "bob")
        for caller in (bob, manager):
            with self.subTest(role=caller.role):
                self.assert_refused(NotPermitted, "not_permitted", caller)

    def test_a_guest_is_not_permitted(self):
        self.assert_refused(NotPermitted, "sign_in_required", None)

    def test_user_not_found(self):
        with self.assertRaises(NotFound) as ctx:
            services.request_user_info(self.root, uuid.uuid4())
        self.assertEqual(ctx.exception.code, "user_not_found")

    def test_a_deleted_user_is_not_found(self):
        services.delete_user(self.root, self.alice.id)
        self.assert_refused(NotFound, "user_not_found", self.root)


class SearchUsersTests(TestCase):
    """SearchUsers (LLD addition for the Admin Dashboard's account search): admins search accounts at their
    store, super admins search every account. Matches part of a username, or a whole email address."""

    def setUp(self):
        self.world = make_world(stocked=False)
        self.store = self.world.store
        self.ogden = make_store("Ogden", self.world.region, lat="41.22", lng="-111.97")
        self.admin = make_user(self.store, "ada", role=roles.ADMIN)
        StaffAssignment(user=self.admin, store=self.store).save()
        self.root = make_user(self.store, "root", role=roles.SUPER_ADMIN)
        self.alice = make_user(self.store, "alice")
        self.alan = make_user(self.store, "alan")
        self.olga = make_user(self.ogden, "olga")  # a customer at another store
        self.rae = make_user(self.ogden, "rae", role=roles.REPAIR_STAFF)  # works at both stores
        for store in (self.store, self.ogden):
            StaffAssignment(user=self.rae, store=store).save()

    def search(self, caller=None, query="", **kwargs):
        users, has_more = services.search_users(caller or self.admin, query, **kwargs)
        return [user.username for user in users], has_more

    def test_an_admin_sees_accounts_at_their_store_only(self):
        usernames, has_more = self.search()
        self.assertEqual(usernames, ["ada", "alan", "alice", "rae", "root"])
        self.assertFalse(has_more)

    def test_matches_part_of_a_username_ignoring_case(self):
        self.assertEqual(self.search(query="AL")[0], ["alan", "alice"])

    def test_matches_a_whole_email_address(self):
        self.assertEqual(self.search(query=" Alice@Example.com ")[0], ["alice"])
        self.assertEqual(self.search(query="example.com")[0], [])

    def test_deleted_accounts_are_not_listed(self):
        services.delete_user(self.root, self.alan.id)
        self.assertNotIn("alan", self.search()[0])
        self.assertEqual(self.search(self.root, query="deleted-")[0], [])

    def test_a_super_admin_searches_every_account_or_one_store(self):
        self.assertEqual(self.search(self.root, query="o")[0], ["olga", "root"])
        self.assertEqual(self.search(self.root, store_id=self.ogden.id)[0], ["olga", "rae"])

    def test_an_admin_may_name_their_own_store(self):
        self.assertEqual(self.search(query="ali", store_id=self.store.id)[0], ["alice"])

    def test_results_are_capped_and_say_so(self):
        usernames, has_more = self.search(self.root, limit=2)
        self.assertEqual((usernames, has_more), (["ada", "alan"], True))

    def test_store_not_found(self):
        with self.assertRaises(NotFound) as ctx:
            self.search(self.root, store_id=uuid.uuid4())
        self.assertEqual(ctx.exception.code, "store_not_found")

    def test_an_admin_cannot_search_another_store(self):
        with self.assertRaises(NotPermitted):
            self.search(store_id=self.ogden.id)

    def test_other_roles_cannot_search(self):
        manager = make_user(self.store, "max", role=roles.MANAGER)
        StaffAssignment(user=manager, store=self.store).save()
        for caller in (manager, self.alice):
            with self.subTest(role=caller.role), self.assertRaises(NotPermitted):
                self.search(caller)
        with self.assertRaises(NotPermitted) as ctx:
            services.search_users(None, "")
        self.assertEqual(ctx.exception.code, "sign_in_required")


class GetStoreDirectoryTests(TestCase):
    """GetStoreDirectory (LLD addition for the Super Admin Dashboard): every store and hub, including ones
    that are turned off, for a nationwide view."""

    def setUp(self):
        self.world = make_world(stocked=False)
        self.region_c = self.world.region
        self.region_a = Region.objects.create(name="A")
        self.logan = self.world.store
        self.ogden = make_store("Ogden", self.region_c, lat="41.22", lng="-111.97")
        self.boise = make_store("Boise", self.region_a, lat="43.6", lng="-116.2")
        self.ogden.is_active = False
        self.ogden.save()
        self.hub = make_hub(self.region_c)
        self.root = make_user(self.logan, "root", role=roles.SUPER_ADMIN)

    def directory(self, caller=None, **kwargs):
        return services.get_store_directory(caller or self.root, **kwargs)

    def test_lists_every_store_and_hub_by_region_then_name(self):
        result = self.directory()
        self.assertEqual([s.name for s in result["stores"]], ["Boise", "Logan Main", "Ogden"])
        self.assertEqual([h.name for h in result["hubs"]], ["Region C Hub"])

    def test_filters_by_words_in_the_name_or_address_and_by_region(self):
        self.assertEqual([s.name for s in self.directory(query="ogd")["stores"]], ["Ogden"])
        self.assertEqual([s.name for s in self.directory(query="1 main st, boise")["stores"]], ["Boise"])
        self.assertEqual(
            [s.name for s in self.directory(region_id=self.region_c.id)["stores"]], ["Logan Main", "Ogden"]
        )
        self.assertEqual(self.directory(region_id=self.region_a.id)["hubs"], [])

    def test_only_a_super_admin_sees_the_directory(self):
        admin = make_user(self.logan, "ada", role=roles.ADMIN)
        StaffAssignment(user=admin, store=self.logan).save()
        with self.assertRaises(NotPermitted):
            self.directory(admin)
        with self.assertRaises(NotPermitted):
            services.get_store_directory(None)


class GetAccessibleInterfacesTests(TestCase):
    """LLD GetAccessibleInterfaces: one test per row of its role table."""

    def setUp(self):
        self.world = make_world(stocked=False)
        self.store = self.world.store
        self.ogden = make_store("Ogden", self.world.region, lat="41.22", lng="-111.97")

    def staff(self, username, role, stores=(), **extra):
        user = make_user(self.store, username, role=role, **extra)
        for store in stores:
            StaffAssignment(user=user, store=store).save()
        return user

    def interfaces(self, user):
        return services.get_accessible_interfaces(user)

    def test_an_account_user_gets_only_the_customer_app(self):
        self.assertEqual(self.interfaces(make_user(self.store, "cara")), [])

    def test_a_manager_gets_the_manager_dashboard_for_their_store(self):
        manager = self.staff("max", roles.MANAGER, [self.store])
        self.assertEqual(
            self.interfaces(manager),
            [
                {
                    "key": "manager_dashboard",
                    "covers": {
                        "stores": [{"id": self.store.id, "name": "Logan Main"}],
                        "region": None,
                        "allStores": False,
                    },
                }
            ],
        )

    def test_an_admin_gets_the_admin_dashboard_for_their_store(self):
        admin = self.staff("ada", roles.ADMIN, [self.ogden])
        [interface] = self.interfaces(admin)
        self.assertEqual(interface["key"], "admin_dashboard")
        self.assertEqual(interface["covers"]["stores"], [{"id": self.ogden.id, "name": "Ogden"}])

    def test_repair_staff_get_the_repair_dashboard_for_every_assigned_store(self):
        repair = self.staff("rae", roles.REPAIR_STAFF, [self.store, self.ogden])
        [interface] = self.interfaces(repair)
        self.assertEqual(interface["key"], "repair_dashboard")
        self.assertEqual([s["name"] for s in interface["covers"]["stores"]], ["Logan Main", "Ogden"])

    def test_a_logistics_manager_gets_the_supply_dashboard_for_their_region(self):
        region = self.world.region
        logistics = self.staff("lou", roles.LOGISTICS_MANAGER, region=region)
        self.assertEqual(
            self.interfaces(logistics),
            [
                {
                    "key": "supply_dashboard",
                    "covers": {"stores": [], "region": {"id": region.id, "name": "C"}, "allStores": False},
                }
            ],
        )

    def test_a_super_admin_gets_three_dashboards_covering_everything(self):
        root = self.staff("root", roles.SUPER_ADMIN)
        result = self.interfaces(root)
        self.assertEqual([i["key"] for i in result], ["super_admin_dashboard", "repair_dashboard", "supply_dashboard"])
        for interface in result:
            self.assertEqual(interface["covers"], {"stores": [], "region": None, "allStores": True})

    def test_staff_with_no_stores_assigned_still_get_their_dashboard(self):
        # A logistics_manager always has a region (database constraint), so only store roles can have none.
        cases = [
            (self.staff("max", roles.MANAGER), "manager_dashboard"),
            (self.staff("rae", roles.REPAIR_STAFF), "repair_dashboard"),
        ]
        for user, key in cases:
            with self.subTest(role=user.role):
                self.assertEqual(
                    self.interfaces(user),
                    [{"key": key, "covers": {"stores": [], "region": None, "allStores": False}}],
                )

    def test_a_guest_is_not_permitted(self):
        with self.assertRaises(NotPermitted) as ctx:
            self.interfaces(None)
        self.assertEqual(ctx.exception.code, "sign_in_required")

    def test_a_deleted_account_is_not_found(self):
        user = self.staff("max", roles.MANAGER, [self.store])
        services.delete_user(self.staff("root", roles.SUPER_ADMIN), user.id)
        user.refresh_from_db()
        with self.assertRaises(NotFound) as ctx:
            self.interfaces(user)
        self.assertEqual(ctx.exception.code, "user_not_found")


WEEKDAYS_9_TO_5 = [{"day_of_week": day, "open_time": time(9), "close_time": time(17)} for day in range(5)]
MIAMI = ("25.761", "-80.192")  # over 1,000 miles from the Salt Lake City hub


class StoreServiceTestCase(TestCase):
    """Shared setup for RegisterStore and UpdateStore: a region with a hub, and staff of each kind."""

    def setUp(self):
        self.world = make_world(stocked=False)
        self.region = self.world.region
        self.hub = make_hub(self.region)
        self.root = make_user(self.world.store, "root", role=roles.SUPER_ADMIN)
        self.admin = make_user(self.world.store, "ada", role=roles.ADMIN)
        self.manager = make_user(self.world.store, "max", role=roles.MANAGER)
        for staff in (self.admin, self.manager):
            StaffAssignment(user=staff, store=self.world.store).save()

    def store_fields(self, **overrides):
        fields = {
            "name": "Ogden North",
            "region_id": self.region.id,
            "address": "200 Washington Blvd, Ogden",
            "latitude": 41.223,
            "longitude": -111.973,
            "time_zone": "America/Denver",
            "opening_hours": WEEKDAYS_9_TO_5,
            "public_key": make_public_key(),
        }
        fields.update(overrides)
        return fields

    def register(self, caller=None, **overrides):
        return services.register_store(caller or self.root, **self.store_fields(**overrides))

    def assert_error(self, exc_type, code, func, *args, **kwargs):
        with self.assertRaises(exc_type) as ctx:
            func(*args, **kwargs)
        self.assertEqual(ctx.exception.code, code)


class RegisterStoreTests(StoreServiceTestCase):
    """LLD RegisterStore."""

    # --- behavior ------------------------------------------------------------------
    def test_registers_an_inactive_store_with_its_node_and_hours(self):
        key = make_public_key()
        result = self.register(public_key=key)
        store = Store.objects.get(id=result.store.id)
        self.assertEqual((store.name, store.region, store.time_zone), ("Ogden North", self.region, "America/Denver"))
        self.assertEqual((store.latitude, store.longitude), (Decimal("41.223000"), Decimal("-111.973000")))
        self.assertFalse(store.is_active)
        self.assertEqual(Node.objects.get(store=store).public_key, key)
        self.assertEqual(result.node.store_id, store.id)
        hours = list(StoreHours.objects.filter(store=store).order_by("day_of_week"))
        self.assertEqual([h.day_of_week for h in hours], [0, 1, 2, 3, 4])
        self.assertEqual((hours[0].open_time, hours[0].close_time), (time(9), time(17)))

    def test_a_day_that_is_not_listed_is_closed(self):
        result = self.register(opening_hours=[{"day_of_week": 5, "open_time": "10:00", "close_time": "14:00"}])
        self.assertEqual(list(result.store.hours.values_list("day_of_week", flat=True)), [5])

    def test_a_store_can_close_after_midnight(self):
        result = self.register(opening_hours=[{"day_of_week": 4, "open_time": "18:00", "close_time": "02:00"}])
        row = result.store.hours.get()
        self.assertEqual((row.open_time, row.close_time), (time(18), time(2)))

    def test_a_store_can_have_no_opening_hours_yet(self):
        result = self.register(opening_hours=[])
        self.assertFalse(result.store.hours.exists())

    def test_returns_the_nearest_hub_and_its_distance(self):
        far_region = Region.objects.create(name="A")
        make_hub(far_region, "Region A Hub", lat=MIAMI[0], lng=MIAMI[1])
        result = self.register()
        self.assertEqual(result.nearest_hub, self.hub)
        self.assertAlmostEqual(result.hub_distance_miles, 32.8, delta=2)
        self.assertEqual(result.warnings, [])

    def test_a_store_with_no_hub_within_1000_miles_is_registered_with_a_warning(self):
        result = self.register(latitude=MIAMI[0], longitude=MIAMI[1], address="1 Ocean Dr, Miami")
        self.assertTrue(Store.objects.filter(id=result.store.id).exists())
        self.assertEqual(result.nearest_hub, self.hub)
        self.assertGreater(result.hub_distance_miles, 1000)
        self.assertEqual([w["code"] for w in result.warnings], ["no_hub_in_range"])

    def test_inactive_hubs_do_not_count(self):
        self.hub.is_active = False
        self.hub.save()
        result = self.register()
        self.assertIsNone(result.nearest_hub)
        self.assertIsNone(result.hub_distance_miles)
        self.assertEqual([w["code"] for w in result.warnings], ["no_hub_in_range"])

    def test_the_store_node_and_hours_are_queued_for_sync(self):
        result = self.register()
        entity_ids = set(SyncOutbox.objects.values_list("entity_id", flat=True))
        self.assertIn(result.store.id, entity_ids)
        self.assertIn(result.node.id, entity_ids)
        self.assertTrue(set(result.store.hours.values_list("id", flat=True)) <= entity_ids)

    def test_writes_an_audit_entry_for_the_store(self):
        result = self.register()
        entry = AuditLog.objects.get(action="register_store")
        self.assertEqual((entry.user, entry.entity_type, entry.entity_id), (self.root, "store", result.store.id))

    def test_the_key_is_stored_in_a_standard_form(self):
        key = make_public_key()
        result = self.register(public_key="\n  " + key.replace("\n", "\r\n") + "  \n")
        self.assertEqual(result.node.public_key, key)

    # --- errors ----------------------------------------------------------------------
    def test_region_not_found(self):
        self.assert_error(InvalidInput, "region_not_found", self.register, region_id=uuid.uuid4())

    def test_name_missing_or_too_long(self):
        self.assert_error(InvalidInput, "store_name_invalid", self.register, name="  ")
        self.assert_error(InvalidInput, "store_name_invalid", self.register, name="x" * 101)

    def test_name_already_used_by_another_store(self):
        self.assert_error(Conflict, "store_name_taken", self.register, name=self.world.store.name.upper())

    def test_address_missing(self):
        self.assert_error(InvalidInput, "address_required", self.register, address=" ")

    def test_address_already_used_by_another_store(self):
        taken = "  " + self.world.store.address.upper() + " "
        self.assert_error(Conflict, "address_in_use", self.register, address=taken)

    def test_coordinates_out_of_range(self):
        for lat, lng in ((90.5, 0), (-91, 0), (0, 180.1), (0, -181)):
            with self.subTest(lat=lat, lng=lng):
                self.assert_error(InvalidInput, "coordinates_out_of_range", self.register, latitude=lat, longitude=lng)

    def test_time_zone_invalid(self):
        for tz in ("Mountain Time", "Mars/Olympus", "", "america/denver"):
            with self.subTest(tz=tz):
                self.assert_error(InvalidInput, "time_zone_invalid", self.register, time_zone=tz)

    def test_opening_hours_invalid(self):
        cases = {
            "day listed twice": [
                {"day_of_week": 0, "open_time": "09:00", "close_time": "17:00"},
                {"day_of_week": 0, "open_time": "18:00", "close_time": "20:00"},
            ],
            "open equals close": [{"day_of_week": 1, "open_time": "09:00", "close_time": "09:00"}],
            "day out of range": [{"day_of_week": 7, "open_time": "09:00", "close_time": "17:00"}],
            "bad time": [{"day_of_week": 2, "open_time": "25:00", "close_time": "17:00"}],
            "missing time": [{"day_of_week": 3, "open_time": "09:00"}],
        }
        for label, hours in cases.items():
            with self.subTest(label):
                self.assert_error(InvalidInput, "opening_hours_invalid", self.register, opening_hours=hours)

    def test_public_key_invalid(self):
        for key in ("", "not a key", "dev-placeholder-key", make_public_key("rsa")):
            with self.subTest(key=key[:20]):
                self.assert_error(InvalidInput, "public_key_invalid", self.register, public_key=key)

    def test_public_key_already_used_by_another_node(self):
        hub_key = Node.objects.get(supply_hub=self.hub).public_key
        self.assert_error(Conflict, "public_key_in_use", self.register, public_key=hub_key)

    def test_nothing_is_saved_when_a_check_fails(self):
        hub_key = Node.objects.get(supply_hub=self.hub).public_key
        stores_before = Store.objects.count()
        with self.assertRaises(Conflict):
            self.register(public_key=hub_key)
        self.assertEqual(Store.objects.count(), stores_before)
        self.assertFalse(AuditLog.objects.filter(action="register_store").exists())

    # --- permissions -------------------------------------------------------------------
    def test_only_a_super_admin_registers_stores(self):
        for caller in (self.admin, self.manager, make_user(self.world.store, "cara")):
            with self.subTest(role=caller.role):
                self.assert_error(NotPermitted, "not_permitted", self.register, caller)
        self.assert_error(NotPermitted, "sign_in_required", services.register_store, None, **self.store_fields())


class RegisterSupplyHubTests(StoreServiceTestCase):
    """LLD RegisterSupplyHub. Region C already has a hub (setUp), so new hubs go in Region B."""

    def setUp(self):
        super().setUp()
        self.region_b = Region.objects.create(name="B")
        self.near = make_store("Ogden North", self.region_b, lat="41.223", lng="-111.973")
        self.far = make_store("Miami Beach", self.region_b, lat=MIAMI[0], lng=MIAMI[1])

    def hub_fields(self, **overrides):
        fields = {
            "name": "Region B Hub",
            "region_id": self.region_b.id,
            "address": "9 Freight Way, Ogden",
            "latitude": 41.19,
            "longitude": -112.0,
            "time_zone": "America/Denver",
            "public_key": make_public_key(),
        }
        fields.update(overrides)
        return fields

    def register_hub(self, caller=None, **overrides):
        return services.register_supply_hub(caller or self.root, **self.hub_fields(**overrides))

    # --- behavior ------------------------------------------------------------------
    def test_registers_the_hub_and_its_node(self):
        key = make_public_key()
        result = self.register_hub(public_key=key)
        hub = SupplyHub.objects.get(id=result.hub.id)
        self.assertEqual((hub.name, hub.region, hub.time_zone), ("Region B Hub", self.region_b, "America/Denver"))
        self.assertEqual((hub.latitude, hub.longitude), (Decimal("41.190000"), Decimal("-112.000000")))
        self.assertEqual(hub.address, "9 Freight Way, Ogden")
        self.assertTrue(hub.is_active)
        self.assertEqual(Node.objects.get(supply_hub=hub).public_key, key)
        self.assertEqual(result.node.supply_hub_id, hub.id)

    def test_lists_the_regions_stores_more_than_1000_miles_away(self):
        result = self.register_hub()
        self.assertEqual([store for store, _ in result.unreachable_stores], [self.far])
        self.assertGreater(result.unreachable_stores[0][1], 1000)

    def test_stores_in_other_regions_are_not_listed(self):
        make_store("Key West", self.region, lat="24.555", lng="-81.780")  # Region C, far away
        result = self.register_hub()
        self.assertEqual([store.name for store, _ in result.unreachable_stores], ["Miami Beach"])

    def test_the_hub_and_node_are_queued_for_sync(self):
        result = self.register_hub()
        entity_ids = set(SyncOutbox.objects.values_list("entity_id", flat=True))
        self.assertIn(result.hub.id, entity_ids)
        self.assertIn(result.node.id, entity_ids)

    def test_writes_an_audit_entry_for_the_hub(self):
        result = self.register_hub()
        entry = AuditLog.objects.get(action="register_supply_hub")
        self.assertEqual((entry.user, entry.entity_type, entry.entity_id), (self.root, "supplyHub", result.hub.id))

    # --- errors ----------------------------------------------------------------------
    def test_region_not_found(self):
        self.assert_error(InvalidInput, "region_not_found", self.register_hub, region_id=uuid.uuid4())

    def test_the_region_already_has_a_hub(self):
        self.assert_error(Conflict, "region_has_hub", self.register_hub, region_id=self.region.id)

    def test_name_missing_or_already_used_by_another_hub(self):
        self.assert_error(InvalidInput, "hub_name_invalid", self.register_hub, name=" ")
        self.assert_error(Conflict, "hub_name_taken", self.register_hub, name=self.hub.name.lower())

    def test_address_missing_or_already_used_by_another_hub(self):
        self.assert_error(InvalidInput, "address_required", self.register_hub, address="")
        self.assert_error(Conflict, "address_in_use", self.register_hub, address=self.hub.address.upper())

    def test_a_hub_may_share_an_address_with_a_store(self):
        self.register_hub(address=self.near.address)

    def test_coordinates_out_of_range(self):
        self.assert_error(InvalidInput, "coordinates_out_of_range", self.register_hub, latitude=-90.01)
        self.assert_error(InvalidInput, "coordinates_out_of_range", self.register_hub, longitude=181)

    def test_time_zone_invalid(self):
        self.assert_error(InvalidInput, "time_zone_invalid", self.register_hub, time_zone="Utah")

    def test_public_key_invalid_or_already_used_by_another_node(self):
        self.assert_error(InvalidInput, "public_key_invalid", self.register_hub, public_key="nope")
        store_key = make_public_key()
        store_node = Node.objects.get(store=self.near)
        store_node.public_key = store_key
        store_node.save()
        self.assert_error(Conflict, "public_key_in_use", self.register_hub, public_key=store_key)

    def test_nothing_is_saved_when_a_check_fails(self):
        with self.assertRaises(InvalidInput):
            self.register_hub(time_zone="Utah")
        self.assertFalse(SupplyHub.objects.filter(region=self.region_b).exists())

    # --- permissions -------------------------------------------------------------------
    def test_only_a_super_admin_registers_hubs(self):
        logistics = make_user(self.world.store, "lou", role=roles.LOGISTICS_MANAGER, region=self.region_b)
        for caller in (self.admin, self.manager, logistics):
            with self.subTest(role=caller.role):
                self.assert_error(NotPermitted, "not_permitted", self.register_hub, caller)
        self.assert_error(NotPermitted, "sign_in_required", services.register_supply_hub, None, **self.hub_fields())


NOTIFY = "notifications.services.notify"
REASON = "The store's server was stolen from the back office."


class RevokeNodeKeyTests(StoreServiceTestCase):
    """LLD RevokeNodeKey. The store node gets a real key first, so replacing it can be checked."""

    def setUp(self):
        super().setUp()
        self.store_node = Node.objects.get(store=self.world.store)
        self.old_key = make_public_key()
        self.store_node.public_key = self.old_key
        self.store_node.save()
        self.hub_node = Node.objects.get(supply_hub=self.hub)
        self.other_root = make_user(self.world.store, "rhea", role=roles.SUPER_ADMIN)

    def revoke(self, caller=None, node=None, reason=REASON, new_public_key=None):
        return services.revoke_node_key(
            caller or self.root, (node or self.store_node).id, reason=reason, new_public_key=new_public_key
        )

    # --- behavior ------------------------------------------------------------------
    def test_revoking_without_a_new_key_revokes_it_and_turns_the_store_off(self):
        node = self.revoke()
        node.refresh_from_db()
        self.assertIsNotNone(node.key_revoked_at)
        self.assertEqual(node.public_key, self.old_key)
        self.world.store.refresh_from_db()
        self.assertFalse(self.world.store.is_active)

    def test_a_new_key_replaces_the_old_one_and_the_store_stays_off(self):
        new_key = make_public_key()
        node = self.revoke(new_public_key=new_key)
        node.refresh_from_db()
        self.assertEqual(node.public_key, new_key)
        self.assertIsNone(node.key_revoked_at)
        self.world.store.refresh_from_db()
        self.assertFalse(self.world.store.is_active)  # turned back on with UpdateStore

    def test_a_revoked_node_gets_a_new_key_later(self):
        self.revoke()
        new_key = make_public_key()
        node = self.revoke(reason="Server rebuilt with a new key pair.", new_public_key=new_key)
        node.refresh_from_db()
        self.assertEqual((node.public_key, node.key_revoked_at), (new_key, None))

    def test_revoking_a_hub_key_turns_the_hub_off(self):
        self.revoke(node=self.hub_node)
        self.hub.refresh_from_db()
        self.assertFalse(self.hub.is_active)

    def test_signatures_from_the_revoked_key_stop_verifying(self):
        private, public = make_key_pair()
        self.store_node.public_key = public
        self.store_node.save()
        signature = sign_as(private, b"batch")
        self.revoke()
        self.assertFalse(keys.verify(self.store_node.id, b"batch", signature))

    def test_the_node_and_store_are_queued_for_sync(self):
        self.revoke()
        changed = set(SyncOutbox.objects.filter(operation="update").values_list("entity_id", flat=True))
        self.assertIn(self.store_node.id, changed)
        self.assertIn(self.world.store.id, changed)

    def test_writes_an_audit_entry_with_the_reason(self):
        self.revoke()
        self.revoke(node=self.hub_node, reason="Hub laptop was lost on the road.")
        store_entry = AuditLog.objects.get(action="store_key_revoked")
        self.assertEqual((store_entry.user, store_entry.entity_id), (self.root, self.store_node.id))
        self.assertEqual(store_entry.details["reason"], REASON)
        self.assertTrue(AuditLog.objects.filter(action="hub_key_revoked", entity_id=self.hub_node.id).exists())

    def test_notifies_other_super_admins_and_the_stores_managers_and_admins(self):
        with mock.patch(NOTIFY) as notify:
            self.revoke()
        notify.assert_called_once()
        recipients = set(notify.call_args.args[0])
        self.assertEqual(recipients, {self.other_root, self.manager, self.admin})
        self.assertEqual(notify.call_args.kwargs["store"], self.world.store)

    def test_a_hub_revocation_notifies_only_other_super_admins(self):
        with mock.patch(NOTIFY) as notify:
            self.revoke(node=self.hub_node)
        self.assertEqual(set(notify.call_args.args[0]), {self.other_root})

    # --- errors ----------------------------------------------------------------------
    def test_node_not_found(self):
        self.assert_error(NotFound, "node_not_found", services.revoke_node_key, self.root, uuid.uuid4(), reason=REASON)

    def test_reason_missing_too_short_or_too_long(self):
        for reason in ("", "   ", "too short", "x" * 1001):
            with self.subTest(length=len(reason)):
                self.assert_error(InvalidInput, "reason_invalid", self.revoke, reason=reason)

    def test_already_revoked_without_a_new_key(self):
        self.revoke()
        self.assert_error(Conflict, "key_already_revoked", self.revoke)

    def test_new_key_invalid_the_same_or_used_by_another_node(self):
        self.assert_error(InvalidInput, "public_key_invalid", self.revoke, new_public_key="nope")
        self.assert_error(InvalidInput, "public_key_unchanged", self.revoke, new_public_key=self.old_key)
        hub_key = self.hub_node.public_key
        self.assert_error(Conflict, "public_key_in_use", self.revoke, new_public_key=hub_key)

    def test_nothing_changes_when_a_check_fails(self):
        with self.assertRaises(InvalidInput):
            self.revoke(new_public_key="nope")
        self.store_node.refresh_from_db()
        self.world.store.refresh_from_db()
        self.assertIsNone(self.store_node.key_revoked_at)
        self.assertTrue(self.world.store.is_active)

    # --- permissions -------------------------------------------------------------------
    def test_only_a_super_admin_revokes_keys(self):
        for caller in (self.admin, self.manager):
            with self.subTest(role=caller.role):
                self.assert_error(NotPermitted, "not_permitted", self.revoke, caller)
        self.assert_error(
            NotPermitted, "sign_in_required", services.revoke_node_key, None, self.store_node.id, reason=REASON
        )


class UpdateStoreTests(StoreServiceTestCase):
    """LLD UpdateStore."""

    def setUp(self):
        super().setUp()
        self.store = self.world.store  # open all day, every day (make_store)
        self.other_store = make_store("Logan South", self.region, lat="41.70", lng="-111.83")

    def update(self, caller=None, store=None, **fields):
        return services.update_store(caller or self.root, (store or self.store).id, **fields)

    # --- behavior ------------------------------------------------------------------
    def test_only_the_fields_given_are_changed(self):
        store, warnings = self.update(name="Logan Central", time_zone="America/Boise")
        store.refresh_from_db()
        self.assertEqual((store.name, store.time_zone), ("Logan Central", "America/Boise"))
        self.assertEqual(store.address, "1 Main St, Logan Main")
        self.assertTrue(store.is_active)
        self.assertEqual(store.hours.count(), 7)
        self.assertEqual(warnings, [])

    def test_moves_the_store(self):
        store, _ = self.update(address="50 Center St, Logan", latitude=41.735, longitude=-111.835)
        store.refresh_from_db()
        self.assertEqual(
            (store.address, store.latitude, store.longitude),
            ("50 Center St, Logan", Decimal("41.735000"), Decimal("-111.835000")),
        )

    def test_keeping_the_stores_own_address_is_not_a_conflict(self):
        self.update(address=self.store.address)

    def test_opening_hours_replace_the_whole_week(self):
        monday = self.store.hours.get(day_of_week=0)
        friday = self.store.hours.get(day_of_week=4)
        self.update(
            opening_hours=[
                {"day_of_week": 0, "open_time": "08:00", "close_time": "20:00"},
                {"day_of_week": 5, "open_time": "10:00", "close_time": "14:00"},
            ]
        )
        rows = {row.day_of_week: row for row in self.store.hours.all()}
        self.assertEqual(set(rows), {0, 5})
        self.assertEqual(rows[0].id, monday.id)  # updated in place, not replaced
        self.assertEqual((rows[0].open_time, rows[0].close_time), (time(8), time(20)))
        self.assertTrue(SyncTombstone.objects.filter(entity_type="storeHours", entity_id=friday.id).exists())

    def test_turning_a_store_off_and_on(self):
        store, _ = self.update(is_active=False)
        store.refresh_from_db()
        self.assertFalse(store.is_active)
        store, _ = self.update(is_active=True)
        store.refresh_from_db()
        self.assertTrue(store.is_active)

    def test_writes_an_audit_entry_with_before_and_after_values(self):
        with mock.patch(AUDIT) as audit:
            self.update(name="Logan Central", is_active=False)
        audit.assert_called_once()
        caller, action, target, details = audit.call_args.args
        self.assertEqual((caller, action, target.id), (self.root, "update_store", self.store.id))
        self.assertEqual(details["changes"]["name"], ["Logan Main", "Logan Central"])
        self.assertEqual(details["changes"]["isActive"], [True, False])

    def test_no_change_writes_no_audit_entry(self):
        with mock.patch(AUDIT) as audit:
            self.update(name=self.store.name)
        audit.assert_not_called()

    def test_the_changed_store_is_queued_for_sync(self):
        self.update(name="Logan Central")
        self.assertTrue(
            SyncOutbox.objects.filter(entity_type="store", entity_id=self.store.id, operation="update").exists()
        )

    # --- errors ----------------------------------------------------------------------
    def test_store_not_found(self):
        self.assert_error(NotFound, "store_not_found", services.update_store, self.root, uuid.uuid4(), name="X")

    def test_each_register_store_check_applies(self):
        cases = [
            (InvalidInput, "store_name_invalid", {"name": ""}),
            (Conflict, "store_name_taken", {"name": "Logan South"}),
            (InvalidInput, "address_required", {"address": " "}),
            (Conflict, "address_in_use", {"address": self.other_store.address}),
            (InvalidInput, "coordinates_out_of_range", {"latitude": 95}),
            (InvalidInput, "coordinates_out_of_range", {"longitude": -200}),
            (InvalidInput, "time_zone_invalid", {"time_zone": "Mars/Olympus"}),
            (
                InvalidInput,
                "opening_hours_invalid",
                {"opening_hours": [{"day_of_week": 0, "open_time": "09:00", "close_time": "09:00"}]},
            ),
        ]
        for exc_type, code, fields in cases:
            with self.subTest(code=code, fields=fields):
                self.assert_error(exc_type, code, self.update, **fields)
        self.store.refresh_from_db()
        self.assertEqual(self.store.name, "Logan Main")

    def test_a_store_cannot_be_turned_on_while_its_key_is_revoked(self):
        self.update(is_active=False)
        node = Node.objects.get(store=self.store)
        node.key_revoked_at = timezone.now()
        node.save()
        self.assert_error(Conflict, "node_key_revoked", self.update, is_active=True)
        self.store.refresh_from_db()
        self.assertFalse(self.store.is_active)

    def test_a_store_can_be_turned_off_while_its_key_is_revoked(self):
        node = Node.objects.get(store=self.store)
        node.key_revoked_at = timezone.now()
        node.save()
        self.update(is_active=False)

    # --- permissions -------------------------------------------------------------------
    def test_an_admin_for_the_store_changes_its_opening_hours(self):
        self.update(self.admin, opening_hours=WEEKDAYS_9_TO_5)
        self.assertEqual(self.store.hours.count(), 5)

    def test_an_admin_cannot_change_any_other_field(self):
        for fields in ({"name": "Mine"}, {"is_active": False}, {"time_zone": "America/Boise"}, {"latitude": 41}):
            with self.subTest(fields=fields):
                self.assert_error(NotPermitted, "store_fields_super_admin_only", self.update, self.admin, **fields)

    def test_an_admin_for_another_store_cannot_change_its_hours(self):
        self.assert_error(
            NotPermitted, "not_permitted", self.update, self.admin, self.other_store, opening_hours=WEEKDAYS_9_TO_5
        )

    def test_other_roles_cannot_update_a_store(self):
        for caller in (self.manager, make_user(self.store, "cara")):
            with self.subTest(role=caller.role):
                self.assert_error(NotPermitted, "not_permitted", self.update, caller, opening_hours=WEEKDAYS_9_TO_5)
        self.assert_error(
            NotPermitted, "sign_in_required", services.update_store, None, self.store.id, opening_hours=[]
        )
