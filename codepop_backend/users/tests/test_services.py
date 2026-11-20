"""Service tests for the users app, one class per LLD function."""

import uuid
from datetime import timedelta
from unittest import mock

from django.conf import settings
from django.test import TestCase
from django.utils import timezone

from common.errors import Conflict, InvalidInput, NotFound, NotPermitted
from common.models import AuditLog, SyncTombstone
from common.testing import make_store, make_user, make_world
from orders import services as orders_services
from orders.models import Order
from users import roles, services
from users.models import FavoriteDrink, Preference, Rating, Region, StaffAssignment, Store, User
from users.tests.factories import make_rating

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
