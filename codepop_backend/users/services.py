"""User Management Module services (LLD > User Management Module).

User service:           create_user_account, request_user_info, edit_user, delete_user,
                        update_staff_assignments, edit_own_profile
Authentication service: authenticate_user, end_session, set_user_frozen, accept_agreement
Recommendation service: get_preferences, set_preferences,
                        add_favorite_drink, remove_favorite_drink, get_favorite_drinks, rate_drink
Store service:          register_store, update_store, register_supply_hub
Contracts for other apps: get_ratings_for

Every function takes the caller (a User, or None for a general user) and checks
permissions itself. Roles and store scope always come from the caller's account,
never from values the app sends.
"""

import functools
import uuid
import zoneinfo
from dataclasses import dataclass
from datetime import UTC, datetime
from datetime import time as dt_time
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from django.conf import settings
from django.contrib.auth import password_validation
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Avg, Count, Q
from django.utils import timezone

from catalog.models import Drink, Ingredient
from common import events
from common.encryption import email_hash
from common.errors import Conflict, InvalidInput, NotFound, NotPermitted
from common.geo import haversine_miles
from common.sync import delete_synced

from . import keys, roles
from .authentication import issue_login_token
from .models import (
    FavoriteDrink,
    Node,
    Preference,
    Rating,
    Region,
    RevokedToken,
    StaffAssignment,
    Store,
    StoreHours,
    SupplyHub,
    User,
)
from .scope import is_staff_for_store, stores_for

NAME_MAX = 150


def this_node_store() -> Store:
    """The store this server runs at (settings.NODE_ID)."""
    node = Node.objects.select_related("store").get(id=settings.NODE_ID)
    if node.store is None:
        raise NotFound("This server is a supply hub, not a store.", code="not_a_store")
    return node.store


# ---------------------------------------------------------------------------
# User service
# ---------------------------------------------------------------------------
@transaction.atomic
def create_user_account(
    caller,
    *,
    name,
    username,
    password,
    email,
    role=roles.ACCOUNT_USER,
    preferences=(),
    store_ids=None,
    region_id=None,
    agreement_version=None,
):
    """LLD CreateUserAccount."""
    store_ids = list(store_ids or [])
    _check_create_permission(caller, role, store_ids)

    name = (name or "").strip()
    if not 1 <= len(name) <= NAME_MAX:
        raise InvalidInput("Please enter your name (up to 150 characters).", code="name_invalid")
    if not username or not email:
        raise InvalidInput("Username and email are required.", code="missing_fields")
    if User.objects.filter(username__iexact=username).exists():
        raise Conflict("That username is already taken.", code="username_taken")
    if User.objects.filter(email_hash=email_hash(email)).exists():
        raise Conflict("An account with that email already exists.", code="email_taken")

    self_signup = caller is None and role == roles.ACCOUNT_USER
    if self_signup and agreement_version != settings.ACCOUNT_AGREEMENT_VERSION:
        raise InvalidInput("Please accept the current account agreement.", code="agreement_not_accepted")

    stores, region = _check_scope_for_role(role, store_ids, region_id)
    home_store = stores[0] if len(stores) == 1 else this_node_store()

    user = User(username=username, name=name, role=role, home_store=home_store, region=region)
    user.set_email(email)
    try:
        password_validation.validate_password(password, user)
    except ValidationError as exc:
        raise InvalidInput(" ".join(exc.messages), code="weak_password") from exc
    user.set_password(password)
    if agreement_version:
        if agreement_version != settings.ACCOUNT_AGREEMENT_VERSION:
            raise InvalidInput("That is not the current account agreement.", code="agreement_outdated")
        user.agreement_version = agreement_version
        user.agreement_accepted_at = timezone.now()
    user.save()

    _replace_preferences(user, preferences)
    for store in stores:
        StaffAssignment(user=user, store=store).save()
    if role != roles.ACCOUNT_USER:
        events.audit(caller, "create_staff_account", user, {"role": role})
    # TODO(Sprint 3): SendConfirmationEmail() once email confirmation is built.
    return user


def _check_create_permission(caller, role, store_ids):
    if role not in dict(roles.ROLE_CHOICES):
        raise InvalidInput("Unknown role.", code="role_invalid")
    if role == roles.ACCOUNT_USER:
        return  # anyone
    if caller is None:
        raise NotPermitted("Only staff can create staff accounts.")
    if caller.role == roles.SUPER_ADMIN:
        return
    if caller.role == roles.ADMIN and role == roles.MANAGER:
        if not store_ids or not all(is_staff_for_store(caller, sid) for sid in store_ids):
            raise NotPermitted("Admins can only add managers to their own store.")
        return
    raise NotPermitted("You can't create that kind of account.")


def _check_scope_for_role(role, store_ids, region_id):
    """LLD staff scope table (under UpdateStaffAssignments): which roles need stores or a region.

    Returns (stores, region). Every store must exist and be active, and the region must exist.
    """
    stores, region = [], None
    store_ids = {str(store_id) for store_id in store_ids or ()}
    if role in roles.STORE_SCOPED_ROLES:
        if not store_ids:
            raise InvalidInput("Pick at least one store for this role.", code="stores_required")
        if role in roles.SINGLE_STORE_ROLES and len(store_ids) != 1:
            raise InvalidInput("Managers and admins cover exactly one store.", code="one_store_required")
        stores = list(Store.objects.filter(id__in=store_ids))
        if len(stores) != len(store_ids):
            raise InvalidInput("One of those stores was not found.", code="store_not_found")
        if not all(store.is_active for store in stores):
            raise InvalidInput("One of those stores is closed. Pick an open store.", code="store_inactive")
    elif store_ids:
        raise InvalidInput("This role does not take stores.", code="stores_not_allowed")
    if role == roles.LOGISTICS_MANAGER:
        if region_id is None:
            raise InvalidInput("Pick the region this logistics manager covers.", code="region_required")
        region = Region.objects.filter(id=region_id).first()
        if region is None:
            raise InvalidInput("That region was not found.", code="region_not_found")
    elif region_id:
        raise InvalidInput("Only logistics managers have a region.", code="region_not_allowed")
    return stores, region


@transaction.atomic
def update_staff_assignments(caller, user_id, *, store_ids=None, region_id=None):
    """LLD UpdateStaffAssignments. Replaces the stores (or region) a staff account covers.

    Returns {"storeIds": [...], "regionId": ...}, the account's new scope.
    """
    if caller is None:
        raise NotPermitted("Please sign in.", code="sign_in_required")
    if caller.role != roles.SUPER_ADMIN:
        raise NotPermitted("Only a super admin can change which stores or region a staff member covers.")
    user = _user_for_update(user_id)
    changes = {}
    stores = _set_staff_scope(user, user.role, store_ids, region_id, changes)
    user.save()
    _replace_staff_assignments(user, stores)
    events.audit(caller, "update_staff_assignments", user, {"changes": changes})
    return {"storeIds": [store.id for store in stores], "regionId": user.region_id}


def _set_staff_scope(user, role, store_ids, region_id, changes):
    """UpdateStaffAssignments steps 1-4 for `role`, on the unsaved user. Returns the new stores.

    The caller saves the user, then calls _replace_staff_assignments(user, stores), in one transaction.
    """
    stores, region = _check_scope_for_role(role, store_ids, region_id)
    before = sorted(str(store_id) for store_id in user.staff_assignments.values_list("store_id", flat=True))
    after = sorted(str(store.id) for store in stores)
    if before != after:
        changes["storeIds"] = [before, after]
    if user.region_id != (region.id if region else None):
        changes["regionId"] = [_str_or_none(user.region_id), _str_or_none(region and region.id)]
    user.region = region
    # As in CreateUserAccount, a staff account with exactly one store has it as its home store, so
    # that store's admins are the ones who manage the account ("admin for the user's store").
    if len(stores) == 1 and stores[0].id != user.home_store_id:
        changes["homeStoreId"] = [str(user.home_store_id), str(stores[0].id)]
        user.home_store = stores[0]
    # Step 3: a login token carries the scope it was issued with, so the user signs in again.
    user.tokens_valid_after = timezone.now()
    # TODO(Sprint 2): step 4, reassign a repair_staff member's open MaintenanceSchedule visits at the
    # stores they no longer cover. Needs a contract from Maintenance (Dev E); none exists yet.
    # TODO(Sprint 2): send a removed assignment to every node right away (step 2) once sync exists (Dev A).
    return stores


def _str_or_none(value):
    return None if value is None else str(value)


def _user_for_update(user_id):
    """The (not deleted) user, locked for the rest of the transaction."""
    user = User.objects.select_for_update().filter(id=user_id, deleted_at__isnull=True).first()
    if user is None:
        raise NotFound("User not found.", code="user_not_found")
    return user


def _replace_staff_assignments(user, stores):
    """Make the user's StaffAssignment rows exactly `stores`."""
    wanted = {store.id for store in stores}
    for assignment in user.staff_assignments.all():
        if assignment.store_id not in wanted:
            delete_synced(assignment)
    have = set(user.staff_assignments.values_list("store_id", flat=True))
    for store in stores:
        if store.id not in have:
            StaffAssignment(user=user, store=store).save()


SEARCH_LIMIT = 50


def search_users(caller, query="", *, store_id=None, limit=SEARCH_LIMIT):
    """SearchUsers (LLD addition: the Admin Dashboard's "account search"). An admin searches the accounts at
    their store (home store there, or staff assigned there); a super admin searches every account, or one
    store's. `query` matches part of a username, or a whole email address (names are encrypted, so they are
    shown but not searched). Deleted accounts are never listed.

    Returns (users, has_more), sorted by username.
    """
    if caller is None:
        raise NotPermitted("Please sign in.", code="sign_in_required")
    if caller.role not in (roles.ADMIN, roles.SUPER_ADMIN):
        raise NotPermitted("Only admins can search accounts.")
    if store_id is not None:
        if not Store.objects.filter(id=store_id).exists():
            raise NotFound("Store not found.", code="store_not_found")
        if not is_staff_for_store(caller, store_id):
            raise NotPermitted("Admins can only search accounts at their own store.")
        store_ids = {store_id}
    else:
        scope = stores_for(caller)
        store_ids = None if scope is None else scope

    users = User.objects.filter(deleted_at__isnull=True)
    if store_ids is not None:
        users = users.filter(Q(home_store_id__in=store_ids) | Q(staff_assignments__store_id__in=store_ids))
    query = str(query or "").strip()
    if query:
        users = users.filter(Q(username__icontains=query) | Q(email_hash=email_hash(query)))
    users = users.distinct().select_related("home_store").prefetch_related("staff_assignments")
    users = list(users.order_by("username")[: limit + 1])
    return users[:limit], len(users) > limit


def get_store_directory(caller, *, query="", region_id=None):
    """GetStoreDirectory (LLD addition: the Super Admin Dashboard's "searchable store list"). Every store and
    supply hub, turned on or off, sorted by region then name. `query` matches part of a name or address.

    Returns {"stores": [Store], "hubs": [SupplyHub]}, each with its region and node loaded.
    """
    if caller is None:
        raise NotPermitted("Please sign in.", code="sign_in_required")
    if caller.role != roles.SUPER_ADMIN:
        raise NotPermitted("Only a super admin can see every store.")
    places = {}
    for model in (Store, SupplyHub):
        rows = model.objects.select_related("region", "node").order_by("region__name", "name")
        if region_id:
            rows = rows.filter(region_id=region_id)
        query = str(query or "").strip()
        if query:
            rows = rows.filter(Q(name__icontains=query) | Q(address__icontains=query))
        places[model] = list(rows)
    return {"stores": places[Store], "hubs": places[SupplyHub]}


def request_user_info(caller, user_id):
    """LLD RequestUserInfo: the user themselves, an admin for the user's (home) store, or a super_admin.

    Only a super admin learns that an id is unknown; anyone else gets "not permitted" either way.
    The view adds the user's preferences (step 2).
    """
    if caller is None:
        raise NotPermitted("Please sign in.", code="sign_in_required")
    user = User.objects.select_related("home_store").filter(id=user_id, deleted_at__isnull=True).first()
    is_self = str(caller.id) == str(user_id)
    if caller.role == roles.SUPER_ADMIN or is_self:
        if user is None:
            raise NotFound("User not found.", code="user_not_found")
        return user
    if user is None or not (caller.role == roles.ADMIN and is_staff_for_store(caller, user.home_store_id)):
        raise NotPermitted("You can't see this account.")
    return user


# Admins may edit these accounts at their own store, and may only give these roles (the same limit
# CreateUserAccount sets). Anything else goes to a super_admin through an Appeal (LLD EditUser).
ADMIN_EDITABLE_ROLES = {roles.ACCOUNT_USER, roles.MANAGER, roles.REPAIR_STAFF}
ADMIN_ASSIGNABLE_ROLES = {roles.ACCOUNT_USER, roles.MANAGER}


@transaction.atomic
def edit_user(
    caller,
    user_id,
    *,
    name=None,
    username=None,
    password=None,
    email=None,
    role=None,
    preferences=None,
    store_ids=None,
    region_id=None,
    notifications_opt_in=None,
    location_opt_in=None,
):
    """LLD EditUser. Only the fields given are changed, and either the whole edit is saved or none of it."""
    if caller is None:
        raise NotPermitted("Please sign in.", code="sign_in_required")
    user = _user_for_update(user_id)
    is_self = user.id == caller.id
    _check_edit_permission(caller, user, is_self)
    if not is_self and (notifications_opt_in is not None or location_opt_in is not None):
        raise NotPermitted(
            "Only the account's owner can change notification and location settings.", code="opt_in_self_only"
        )

    changes = {}  # field -> [before, after], or "changed" for personal data kept out of the audit log
    if name is not None:
        name = name.strip()
        if not 1 <= len(name) <= NAME_MAX:
            raise InvalidInput("Please enter a name (up to 150 characters).", code="name_invalid")
        if name != user.name:
            user.name = name
            changes["name"] = "changed"
    if username is not None and username != user.username:
        username = username.strip()
        if not 1 <= len(username) <= User._meta.get_field("username").max_length:
            raise InvalidInput("Please enter a username (up to 150 characters).", code="username_invalid")
        if User.objects.filter(username__iexact=username).exclude(id=user.id).exists():
            raise Conflict("That username is already taken.", code="username_taken")
        changes["username"] = [user.username, username]
        user.username = username
    if email is not None and email_hash(email) != user.email_hash:
        if User.objects.filter(email_hash=email_hash(email)).exists():
            raise Conflict("An account with that email already exists.", code="email_taken")
        user.set_email(email)  # re-encrypts, recomputes emailHash, and clears emailConfirmedAt
        changes["email"] = "changed"
        # TODO(Sprint 3): SendConfirmationEmail() once email confirmation is built.
    if password is not None:
        try:
            password_validation.validate_password(password, user)
        except ValidationError as exc:
            raise InvalidInput(" ".join(exc.messages), code="weak_password") from exc
        user.set_password(password)
        changes["password"] = "changed"
    for field, value in (("notifications_opt_in", notifications_opt_in), ("location_opt_in", location_opt_in)):
        if value is not None and bool(value) != getattr(user, field):
            changes[field] = [getattr(user, field), bool(value)]
            setattr(user, field, bool(value))

    stores = None
    if role is not None and role != user.role:
        stores = _change_role(caller, user, is_self, role, store_ids, region_id, changes)
    elif store_ids or region_id:
        raise InvalidInput(
            "Stores and regions change with the role. To move a staff member, update their assignments.",
            code="role_required",
        )

    if changes:
        user.save()
    if preferences is not None:
        _replace_preferences(user, preferences)
        changes["preferences"] = "replaced"
    if stores is not None:
        _replace_staff_assignments(user, stores)
    if changes and ("role" in changes or not is_self):
        events.audit(caller, "edit_user", user, {"changes": changes})
    return user


def _check_edit_permission(caller, user, is_self):
    if is_self or caller.role == roles.SUPER_ADMIN:
        return
    if (
        caller.role == roles.ADMIN
        and user.role in ADMIN_EDITABLE_ROLES
        and is_staff_for_store(caller, user.home_store_id)
    ):
        return
    raise NotPermitted("You can't change this account. An admin can ask a super admin through an appeal.")


def _change_role(caller, user, is_self, role, store_ids, region_id, changes):
    """EditUser step 4: check the new role and its scope, then set it. Returns the new stores."""
    if role not in dict(roles.ROLE_CHOICES):
        raise InvalidInput("Unknown role.", code="role_invalid")
    if is_self:
        raise NotPermitted("You can't change your own role.", code="role_change_not_permitted")
    if caller.role == roles.ADMIN and (
        role not in ADMIN_ASSIGNABLE_ROLES or not all(is_staff_for_store(caller, sid) for sid in store_ids or ())
    ):
        raise NotPermitted("Admins can only make accounts managers at their own store.")
    # Step 4: "calls UpdateStaffAssignments() with the new role's StoreIDs and RegionID".
    stores = _set_staff_scope(user, role, store_ids, region_id, changes)
    changes["role"] = [user.role, role]
    user.role = role
    return stores


@transaction.atomic
def delete_user(caller, user_id):
    """LLD DeleteUser. Anonymizes the account (users are never hard-deleted) and removes its own rows.

    Ratings, orders and payments keep pointing at the anonymized row, so store history is kept.
    """
    if caller is None:
        raise NotPermitted("Please sign in.", code="sign_in_required")
    user = User.objects.select_for_update().filter(id=user_id).first()
    if user is None:
        raise NotFound("User not found.", code="user_not_found")
    _check_edit_permission(caller, user, user.id == caller.id)
    if user.deleted_at is not None:
        raise Conflict("This account has already been deleted.", code="user_already_deleted")

    # Step 2: anonymize the row.
    now = timezone.now()
    user.deleted_at = now
    user.username = f"deleted-{user.id}"
    user.name = user.email = user.email_hash = user.email_confirmed_at = None
    user.set_unusable_password()
    user.tokens_valid_after = now
    user.save()

    # Step 3: the user's own rows. Ratings stay, without the comment.
    for rows in (user.preferences.all(), user.favorites.all(), user.staff_assignments.all()):
        for row in rows:
            delete_synced(row)
    for rating in user.ratings.exclude(comment=None):
        rating.comment = None
        rating.save(update_fields=["comment"])
    # TODO(Sprint 3): delete EmailConfirmationToken rows once that table exists (Sprint 3, Dev B).
    # TODO(Sprint 2): delete PushDevice rows once the notifications app has them (Dev F).
    # TODO(Sprint 2): step 4, each node deletes the user's Notifications and empties their ChatMessages
    # when the deletion reaches it through sync (Dev A sync, Dev F tables).

    # Step 5. No personal data: the target id is all the log needs.
    events.audit(caller, "delete_user", user)
    return True


def edit_own_profile(caller, *, name=None, home_store_id=None, location_opt_in=None, notifications_opt_in=None):
    """The parts of LLD EditUser a customer changes about themselves."""
    fields = []
    if name is not None:
        name = name.strip()
        if not 1 <= len(name) <= NAME_MAX:
            raise InvalidInput("Please enter your name (up to 150 characters).", code="name_invalid")
        caller.name = name
        fields.append("name")
    if home_store_id is not None:
        store = Store.objects.filter(id=home_store_id, is_active=True).first()
        if store is None:
            raise NotFound("Store not found.", code="store_not_found")
        caller.home_store = store
        fields.append("home_store")
    for field, value in (("location_opt_in", location_opt_in), ("notifications_opt_in", notifications_opt_in)):
        if value is not None:
            setattr(caller, field, bool(value))
            fields.append(field)
    if fields:
        caller.save(update_fields=fields)
    return caller


# ---------------------------------------------------------------------------
# Authentication service
# ---------------------------------------------------------------------------
def authenticate_user(username_or_email, password):
    """LLD AuthenticateUser. Returns (user, token string, agreement_required)."""
    invalid = InvalidInput("Incorrect username/email or password.", code="invalid_credentials")
    identifier = (username_or_email or "").strip()
    if "@" in identifier:
        user = User.objects.filter(email_hash=email_hash(identifier)).first()
    else:
        user = User.objects.filter(username__iexact=identifier).first()
    if user is None or user.deleted_at is not None or not user.check_password(password or ""):
        raise invalid
    if user.is_frozen:
        raise NotPermitted("This account is frozen. Contact CodePop support.", code="account_frozen")
    if settings.REQUIRE_EMAIL_CONFIRMATION and user.email_confirmed_at is None:
        raise NotPermitted("Please confirm your email first.", code="email_not_confirmed")
    user.last_login = timezone.now()
    user.save(update_fields=["last_login"])
    token = issue_login_token(user)
    return user, str(token), user.agreement_required


def end_session(caller, token):
    """LLD EndSession: revoke this login token everywhere."""
    if caller is None or token is None:
        raise InvalidInput("Token invalid.", code="token_invalid")
    if not RevokedToken.objects.filter(token_id=token["jti"]).exists():
        expires_at = datetime.fromtimestamp(int(token["exp"]), UTC)
        RevokedToken(user=caller, token_id=token["jti"], expires_at=expires_at).save()
    # TODO(Sprint 2): RemovePushDevice(DeviceToken) when push devices exist.
    return True


@transaction.atomic
def set_user_frozen(caller, user_id, frozen):
    """LLD SetUserFrozen. Freezing signs the user out; every request checks isFrozen (authentication.py)."""
    if caller is None:
        raise NotPermitted("Please sign in.", code="sign_in_required")
    user = _user_for_update(user_id)
    if user.id == caller.id and caller.role == roles.SUPER_ADMIN:
        raise NotPermitted("You can't freeze your own account.", code="freeze_self_not_permitted")
    # Same limits as EditUser: an admin for the user's store, or a super_admin. Nobody else, not even
    # the user themselves; other admin requests go through an Appeal.
    _check_edit_permission(caller, user, is_self=False)

    frozen = bool(frozen)
    if user.is_frozen == frozen:
        return True
    user.is_frozen = frozen
    if frozen:
        user.tokens_valid_after = timezone.now()
    user.save()
    # TODO(Sprint 2): step 3, send the change to every node right away once sync exists (Dev A).
    events.audit(caller, "set_user_frozen", user, {"frozen": frozen})
    return True


REASON_MIN, REASON_MAX = 10, 1000


@transaction.atomic
def revoke_node_key(caller, node_id, *, reason, new_public_key=None):
    """LLD RevokeNodeKey. Revokes a store's or hub's key and turns the store or hub off; with a new key, the
    node can sign again, but its store or hub stays off until it is turned back on (UpdateStore).

    Returns the Node.
    """
    if caller is None:
        raise NotPermitted("Please sign in.", code="sign_in_required")
    if caller.role != roles.SUPER_ADMIN:
        raise NotPermitted("Only a super admin can revoke a store's or hub's key.")

    # Step 1: every check runs before anything changes.
    node = Node.objects.select_for_update(of=("self",)).select_related("store", "supply_hub").filter(id=node_id).first()
    if node is None:
        raise NotFound("Store or hub node not found.", code="node_not_found")
    reason = str(reason or "").strip()
    if not REASON_MIN <= len(reason) <= REASON_MAX:
        raise InvalidInput(
            f"Please explain why the key is revoked ({REASON_MIN} to {REASON_MAX} characters).",
            code="reason_invalid",
        )
    if new_public_key is None:
        if node.key_revoked_at is not None:
            raise Conflict(
                "This key is already revoked. Send the node's new public key to replace it.",
                code="key_already_revoked",
            )
    else:
        new_public_key = keys.normalize_public_key(new_public_key)
        if new_public_key == node.public_key:
            raise InvalidInput("The new key is the same as the old one.", code="public_key_unchanged")
        new_public_key = _check_new_public_key(new_public_key)

    # Step 2: revoke, turn the store or hub off, and replace the key when a new one is given.
    place = node.store or node.supply_hub
    place.is_active = False
    place.save()
    node.key_revoked_at = timezone.now()
    if new_public_key is not None:
        node.public_key, node.key_revoked_at = new_public_key, None
    node.save()
    # TODO(Sprint 2): step 3, send the change to every node right away once sync exists (Dev A).
    # TODO(Sprint 2): step 4, the node signs its unaccepted SyncOutbox changes again with the new key and
    # resends them. That runs on the node itself, in the sync engine (Dev A).

    # Step 5.
    kind = "store" if node.store_id else "hub"
    events.audit(caller, f"{kind}_key_revoked", node, {"reason": reason, "newKeyGiven": new_public_key is not None})
    _notify_key_revoked(caller, node, place, kind, reason)
    return node


def _notify_key_revoked(caller, node, place, kind, reason):
    from notifications import services as notifications

    from .scope import admins_for, managers_for

    recipients = set(
        User.objects.filter(role=roles.SUPER_ADMIN, deleted_at__isnull=True, is_frozen=False).exclude(id=caller.id)
    )
    if node.store_id:
        recipients |= set(managers_for(node.store)) | set(admins_for(node.store))
    if recipients:
        notifications.notify(
            recipients,
            notifications.OTHER,
            f"The security key for {kind} {place.name} was revoked, so it is turned off. Reason: {reason}",
            store=node.store,
        )


# The role table under LLD GetAccessibleInterfaces. account_user gets only the customer app, so no entry.
INTERFACES_BY_ROLE = {
    roles.MANAGER: ["manager_dashboard"],
    roles.ADMIN: ["admin_dashboard"],
    roles.REPAIR_STAFF: ["repair_dashboard"],
    roles.LOGISTICS_MANAGER: ["supply_dashboard"],
    roles.SUPER_ADMIN: ["super_admin_dashboard", "repair_dashboard", "supply_dashboard"],
}


def get_accessible_interfaces(caller):
    """LLD GetAccessibleInterfaces for the signed-in user. This only tells the app which screens to show;
    every other function still checks role and scope itself.

    Returns [{"key", "covers": {"stores": [{id, name}], "region": {id, name} | None, "allStores": bool}}].
    """
    if caller is None:
        raise NotPermitted("Please sign in.", code="sign_in_required")
    user = User.objects.select_related("region").filter(id=caller.id, deleted_at__isnull=True).first()
    if user is None:
        raise NotFound("User not found.", code="user_not_found")

    # Step 3: the stores or region each dashboard covers. Staff with none assigned still get the dashboard.
    everything = user.role == roles.SUPER_ADMIN
    stores = []
    if user.role in roles.STORE_SCOPED_ROLES:
        stores = [
            {"id": store.id, "name": store.name}
            for store in Store.objects.filter(staff_assignments__user=user).order_by("name")
        ]
    region = {"id": user.region.id, "name": user.region.name} if user.region else None
    return [
        {"key": key, "covers": {"stores": list(stores), "region": region, "allStores": everything}}
        for key in INTERFACES_BY_ROLE.get(user.role, [])
    ]


def accept_agreement(caller, version):
    """LLD AcceptAgreement."""
    if version != settings.ACCOUNT_AGREEMENT_VERSION:
        raise InvalidInput("That is not the current account agreement.", code="agreement_outdated")
    caller.agreement_version = version
    caller.agreement_accepted_at = timezone.now()
    caller.save(update_fields=["agreement_version", "agreement_accepted_at"])
    return caller


# ---------------------------------------------------------------------------
# Recommendation service: preferences and favorites
# ---------------------------------------------------------------------------
def _require_self(caller, user_id=None):
    if caller is None:
        raise NotPermitted("Sign in to save preferences and favorites.", code="sign_in_required")
    if user_id is not None and str(user_id) != str(caller.id):
        raise NotPermitted()


def get_preferences(caller):
    _require_self(caller)
    return list(caller.preferences.select_related("ingredient").order_by("ingredient__name"))


@transaction.atomic
def set_preferences(caller, preferences):
    """Replace the caller's likes and dislikes with `preferences` [(ingredient_id, 'like'|'dislike')]."""
    _require_self(caller)
    _replace_preferences(caller, preferences)
    return get_preferences(caller)


def _replace_preferences(user, preferences):
    wanted = {}
    for ingredient_id, kind in preferences or ():
        if kind not in (Preference.LIKE, Preference.DISLIKE):
            raise InvalidInput("Preferences must be 'like' or 'dislike'.", code="preference_invalid")
        wanted[str(ingredient_id)] = kind
    found = {str(i) for i in Ingredient.objects.filter(id__in=wanted, is_active=True).values_list("id", flat=True)}
    if found != set(wanted):
        raise InvalidInput("One of those ingredients was not found.", code="ingredient_not_found")

    existing = {str(p.ingredient_id): p for p in user.preferences.all()}
    for ingredient_id, pref in existing.items():
        if ingredient_id not in wanted:
            delete_synced(pref)
    for ingredient_id, kind in wanted.items():
        pref = existing.get(ingredient_id)
        if pref is None:
            Preference(user=user, ingredient_id=ingredient_id, preference_type=kind).save()
        elif pref.preference_type != kind:
            pref.preference_type = kind
            pref.save(update_fields=["preference_type"])


def add_favorite_drink(caller, drink_id):
    """LLD AddFavoriteDrink. Adding an existing favorite does nothing."""
    _require_self(caller)
    drink = Drink.objects.filter(id=drink_id).first()
    if drink is None:
        raise NotFound("Drink not found.", code="drink_not_found")
    if not FavoriteDrink.objects.filter(user=caller, drink=drink).exists():
        FavoriteDrink(user=caller, drink=drink).save()
    return True


def remove_favorite_drink(caller, drink_id):
    """LLD RemoveFavoriteDrink."""
    _require_self(caller)
    for favorite in FavoriteDrink.objects.filter(user=caller, drink_id=drink_id):
        delete_synced(favorite)
    return True


def get_favorite_drinks(caller):
    """LLD GetFavoriteDrinks."""
    _require_self(caller)
    ids = caller.favorites.order_by("-created_at").values_list("drink_id", flat=True)
    from catalog.services import load_drinks

    return load_drinks(list(ids))


def get_ratings_for(user=None, drink_ids=None) -> dict:
    """Rating summaries for other modules (contract: Accounts -> AI, Inventory).

    Returns {drink_id: {"averageRating": Decimal | None, "ratingCount": int, "userRating": int | None}}
    for each id in `drink_ids` (every rated drink when None), keyed by the ids exactly as given.
    `averageRating` is rounded to 2 places and is None for an unrated drink. `userRating` is
    `user`'s own rating, or None when `user` is None or has not rated the drink.
    Uses one query, plus one more when `user` is given.
    """
    if drink_ids is None:
        wanted = None
    else:
        wanted = {}  # parsed UUID -> the ids the caller used for it
        for given in drink_ids:
            try:
                wanted.setdefault(uuid.UUID(str(given)), []).append(given)
            except ValueError:
                pass  # not a drink id, so it reads as unrated

    ratings = Rating.objects.all() if wanted is None else Rating.objects.filter(drink_id__in=wanted)
    totals = {
        row["drink_id"]: row for row in ratings.values("drink_id").annotate(average=Avg("rating"), count=Count("id"))
    }
    own = {}
    if user is not None:
        own = dict(ratings.filter(user=user).values_list("drink_id", "rating"))

    def summary(drink_id):
        row = totals.get(drink_id)
        average = None if row is None else Decimal(str(row["average"])).quantize(Decimal("0.01"), ROUND_HALF_UP)
        return {"averageRating": average, "ratingCount": row["count"] if row else 0, "userRating": own.get(drink_id)}

    if wanted is None:
        return {drink_id: summary(drink_id) for drink_id in totals}
    result = {given: summary(None) for given in drink_ids}  # ids that are not UUIDs read as unrated
    for drink_id, given_ids in wanted.items():
        for given in given_ids:
            result[given] = summary(drink_id)
    return result


RATING_MIN, RATING_MAX = 1, 5
COMPLAINT_MAX_STARS = 2  # LLD RateDrink step 3: "2 stars or lower" opens a complaint


def rate_drink(caller, *, drink_id, order_id, rating, comment=None):
    """LLD RateDrink. Saves (or updates) the caller's one rating for a drink they ordered.

    Returns (Rating, ticket_id). ticket_id is the complaint ticket opened, reopened, or
    updated for a rating of 2 stars or lower, else None.
    """
    from chatbot import services as chatbot_services
    from orders import services as orders_services

    _require_self(caller)
    if isinstance(rating, bool) or not isinstance(rating, int) or not RATING_MIN <= rating <= RATING_MAX:
        raise InvalidInput("Choose a rating from 1 to 5 stars.", code="rating_out_of_range")

    # Step 1: the order must be the caller's own. GetOrderInfo also shows an order to the
    # store's staff, so the owner is checked here too; either way the caller sees "not found".
    order = orders_services.get_order_info(caller, order_id)
    if str(order["userId"]) != str(caller.id):
        raise NotFound("Order not found.", code="order_not_found")
    # TODO(Sprint 2): orders at another store's node, once GetOrderInfo reaches known stores.
    ordered_drink_ids = {str(item["drink"]["id"]) for item in order["items"] if item["drink"]}
    if str(drink_id) not in ordered_drink_ids:
        raise InvalidInput("You can only rate drinks from that order.", code="drink_not_in_order")

    comment = (comment or "").strip() or None
    with transaction.atomic():
        # Step 2: one rating per user and drink, so an existing rating is updated.
        saved = Rating.objects.select_for_update().filter(user=caller, drink_id=drink_id).first()
        if saved is None:
            saved = Rating(user=caller, drink_id=drink_id, order_id=order_id, rating=rating, comment=comment)
            saved.save()
        else:
            saved.order_id, saved.rating, saved.comment = order_id, rating, comment
            saved.save(update_fields=["order_id", "rating", "comment"])

        # Steps 3-4 (ticket, chat message, notifying the store's managers) are the chatbot's.
        ticket_id = None
        if rating <= COMPLAINT_MAX_STARS:
            ticket_id = chatbot_services.open_rating_complaint(saved, comment)
    return saved, ticket_id


# ---------------------------------------------------------------------------
# Store service (stores and their opening hours)
# ---------------------------------------------------------------------------
HUB_RANGE_MILES = 1000  # LLD: a hub supplies stores up to 1,000 miles away
COORDINATE_STEP = Decimal("0.000001")  # store.latitude / longitude keep 6 decimal places


@dataclass
class StoreRegistration:
    """What RegisterStore returns: the store, its node, and the nearest active hub (None if there is none)."""

    store: Store
    node: Node
    nearest_hub: SupplyHub | None
    hub_distance_miles: float | None
    warnings: list  # [{code, message}]


@transaction.atomic
def register_store(
    caller, *, name, region_id, address, latitude, longitude, time_zone, opening_hours, public_key
) -> StoreRegistration:
    """LLD RegisterStore. The store starts turned off; UpdateStore turns it on once its node is ready."""
    if caller is None:
        raise NotPermitted("Please sign in.", code="sign_in_required")
    if caller.role != roles.SUPER_ADMIN:
        raise NotPermitted("Only a super admin can register stores.")

    # Steps 1-2: every check runs before anything is saved.
    region = _find_region(region_id)
    store = Store(region=region, is_active=False)
    _set_place_fields(
        store, {}, name=name, address=address, latitude=latitude, longitude=longitude, time_zone=time_zone
    )
    hours = _check_opening_hours(opening_hours)
    public_key = _check_new_public_key(public_key)

    # Step 3: a store far from every hub is still registered, with a warning.
    hub, miles = _nearest_hub(store.latitude, store.longitude)

    # Step 4: saving each row also queues it for sync (SyncOutbox).
    store.save()
    node = Node(store=store, public_key=public_key)
    node.save()
    for day, open_time, close_time in hours:
        StoreHours(store=store, day_of_week=day, open_time=open_time, close_time=close_time).save()
    events.audit(caller, "register_store", store, {"regionId": str(region.id), "nodeId": str(node.id)})
    return StoreRegistration(store, node, hub, miles, _hub_warnings(hub, miles))


@dataclass
class HubRegistration:
    """What RegisterSupplyHub returns: the hub, its node, and [(store, miles)] for the region's stores it
    cannot reach (over 1,000 miles away), farthest first."""

    hub: SupplyHub
    node: Node
    unreachable_stores: list


@transaction.atomic
def register_supply_hub(caller, *, name, region_id, address, latitude, longitude, time_zone, public_key):
    """LLD RegisterSupplyHub. Each region has one hub."""
    if caller is None:
        raise NotPermitted("Please sign in.", code="sign_in_required")
    if caller.role != roles.SUPER_ADMIN:
        raise NotPermitted("Only a super admin can register supply hubs.")

    # Step 1: every check runs before anything is saved.
    region = _find_region(region_id)
    if SupplyHub.objects.filter(region=region).exists():
        raise Conflict(f"Region {region.name} already has a supply hub.", code="region_has_hub")
    hub = SupplyHub(region=region)
    _set_place_fields(hub, {}, name=name, address=address, latitude=latitude, longitude=longitude, time_zone=time_zone)
    public_key = _check_new_public_key(public_key)

    # Step 2: saving each row also queues it for sync (SyncOutbox).
    hub.save()
    node = Node(supply_hub=hub, public_key=public_key)
    node.save()

    # Step 3: the region's stores this hub can't supply. Inactive stores are listed too, since a newly
    # registered store stays off until its node is ready.
    unreachable = []
    for store in Store.objects.filter(region=region):
        miles = round(haversine_miles(hub.latitude, hub.longitude, store.latitude, store.longitude), 1)
        if miles > HUB_RANGE_MILES:
            unreachable.append((store, miles))
    unreachable.sort(key=lambda pair: -pair[1])

    events.audit(caller, "register_supply_hub", hub, {"regionId": str(region.id), "nodeId": str(node.id)})
    return HubRegistration(hub, node, unreachable)


@transaction.atomic
def update_store(
    caller,
    store_id,
    *,
    name=None,
    address=None,
    latitude=None,
    longitude=None,
    time_zone=None,
    opening_hours=None,
    is_active=None,
):
    """LLD UpdateStore. Only the fields given are changed. The region never changes.

    Returns (store, warnings).
    """
    if caller is None:
        raise NotPermitted("Please sign in.", code="sign_in_required")
    store = Store.objects.select_for_update().filter(id=store_id).first()
    if store is None:
        raise NotFound("Store not found.", code="store_not_found")
    other_fields = (name, address, latitude, longitude, time_zone, is_active)
    if caller.role == roles.SUPER_ADMIN:
        pass
    elif caller.role == roles.ADMIN and is_staff_for_store(caller, store.id):
        if any(value is not None for value in other_fields):
            raise NotPermitted(
                "Admins can change their store's opening hours. A super admin changes everything else.",
                code="store_fields_super_admin_only",
            )
    else:
        raise NotPermitted("You can't change this store.")

    # Step 1: check every field given before saving anything.
    changes = {}  # field -> [before, after]
    _set_place_fields(
        store, changes, name=name, address=address, latitude=latitude, longitude=longitude, time_zone=time_zone
    )
    hours = None if opening_hours is None else _check_opening_hours(opening_hours)
    if is_active is not None and bool(is_active) != store.is_active:
        # Step 4: a store can only be turned on while its node's key is not revoked.
        if is_active and Node.objects.filter(store=store, key_revoked_at__isnull=False).exists():
            raise Conflict(
                "This store's node key is revoked. Give the node a new key before turning the store on.",
                code="node_key_revoked",
            )
        changes["isActive"] = [store.is_active, bool(is_active)]
        store.is_active = bool(is_active)

    # Step 2: save the store, then replace the week's hours.
    if changes:
        store.save()
    if hours is not None:
        before, after = _replace_store_hours(store, hours)
        if before != after:
            changes["openingHours"] = [before, after]

    warnings = []
    # TODO(Sprint 2): step 3, notify users whose scheduled orders fall outside the new hours. Needs a
    # contract from Orders (Dev C) that lists a store's scheduled orders; none exists yet.
    # TODO(Sprint 2): step 5, after a move, warn about SupplySchedules whose hub is now over 1,000 miles
    # away. Needs a contract from Forecasting (Dev D); none exists yet.
    # Step 6 needs no code: StoreHours keep their local times when the time zone changes.
    if changes:
        events.audit(caller, "update_store", store, {"changes": changes})
    return store, warnings


def _find_region(region_id):
    region = Region.objects.filter(id=region_id).first()
    if region is None:
        raise InvalidInput("That region was not found.", code="region_not_found")
    return region


def _check_new_public_key(public_key):
    """RegisterStore step 2 (also RegisterSupplyHub): a valid key no other node uses, in standard form."""
    public_key = keys.normalize_public_key(public_key)
    if Node.objects.filter(public_key=public_key).exists():
        raise Conflict("Another store or hub already uses that public key.", code="public_key_in_use")
    return public_key


def _set_place_fields(place, changes, *, name, address, latitude, longitude, time_zone):
    """RegisterStore step 1 checks for each field given (not None), set on `place`, a Store or a SupplyHub.
    Names and addresses are compared with other places of the same kind only. Records [before, after] in
    `changes` for each field that changes."""
    model = type(place)
    noun = "hub" if model is SupplyHub else "store"
    others = model.objects.exclude(id=place.id)
    updates = {}
    if name is not None:
        name = str(name).strip()
        name_max = model._meta.get_field("name").max_length
        if not 1 <= len(name) <= name_max:
            raise InvalidInput(
                f"Please enter a {noun} name (up to {name_max} characters).", code=f"{noun}_name_invalid"
            )
        if others.filter(name__iexact=name).exists():
            raise Conflict(f"Another {noun} already has that name.", code=f"{noun}_name_taken")
        updates["name"] = name
    if address is not None:
        address = str(address).strip()
        if not address:
            raise InvalidInput(f"Please enter the {noun}'s address.", code="address_required")
        if others.filter(address__iexact=address).exists():
            raise Conflict(f"Another {noun} already uses that address.", code="address_in_use")
        updates["address"] = address
    if latitude is not None:
        updates["latitude"] = _coordinate(latitude, 90)
    if longitude is not None:
        updates["longitude"] = _coordinate(longitude, 180)
    if time_zone is not None:
        if time_zone not in _time_zones():
            raise InvalidInput(
                "Please pick a time zone from the list (for example America/Denver).", code="time_zone_invalid"
            )
        updates["time_zone"] = time_zone

    labels = {"time_zone": "timeZone"}
    for attr, value in updates.items():
        before = getattr(place, attr)
        if before != value:
            changes[labels.get(attr, attr)] = [_str_or_none(before), _str_or_none(value)]
            setattr(place, attr, value)


def _coordinate(value, limit):
    try:
        number = Decimal(str(value)).quantize(COORDINATE_STEP)
    except (InvalidOperation, ValueError):
        number = None
    if number is None or not -limit <= number <= limit:
        raise InvalidInput(
            "Latitude must be between -90 and 90, and longitude between -180 and 180.",
            code="coordinates_out_of_range",
        )
    return number


@functools.cache
def _time_zones():
    return frozenset(zoneinfo.available_timezones())


def _check_opening_hours(opening_hours):
    """RegisterStore step 1: a list of {day_of_week, open_time, close_time}, at most one per day.
    Times are `datetime.time` or "HH:MM" text. Returns [(day, open_time, close_time)] sorted by day."""
    invalid = InvalidInput(
        "Opening hours need a day (0 = Monday to 6 = Sunday), an opening time and a different closing time, "
        "with each day listed at most once.",
        code="opening_hours_invalid",
    )
    hours = {}
    try:
        for entry in opening_hours:
            day = entry["day_of_week"]
            open_time, close_time = _time_of(entry["open_time"]), _time_of(entry["close_time"])
            if isinstance(day, bool) or not isinstance(day, int) or not 0 <= day <= 6:
                raise invalid
            if day in hours or open_time == close_time:
                raise invalid
            hours[day] = (open_time, close_time)
    except (KeyError, TypeError, ValueError) as exc:
        raise invalid from exc
    return [(day, *hours[day]) for day in sorted(hours)]


def _time_of(value):
    if isinstance(value, dt_time):
        return value
    return dt_time.fromisoformat(str(value))


def _replace_store_hours(store, hours):
    """UpdateStore step 2: make the store's StoreHours exactly `hours`. Returns the week before and after,
    as text, for the audit log."""
    existing = {row.day_of_week: row for row in store.hours.all()}
    before = _hours_text(existing.values())
    wanted = {day: (open_time, close_time) for day, open_time, close_time in hours}
    for day, row in existing.items():
        if day not in wanted:
            delete_synced(row)
    for day, (open_time, close_time) in wanted.items():
        row = existing.get(day)
        if row is None:
            StoreHours(store=store, day_of_week=day, open_time=open_time, close_time=close_time).save()
        elif (row.open_time, row.close_time) != (open_time, close_time):
            row.open_time, row.close_time = open_time, close_time
            row.save()
    return before, _hours_text(store.hours.all())


def _hours_text(rows):
    return [
        f"{row.day_of_week} {row.open_time:%H:%M}-{row.close_time:%H:%M}"
        for row in sorted(rows, key=lambda row: row.day_of_week)
    ]


def _nearest_hub(latitude, longitude):
    """RegisterStore step 3: the nearest active hub and its straight-line distance in miles."""
    best, best_miles = None, None
    for hub in SupplyHub.objects.filter(is_active=True):
        miles = haversine_miles(latitude, longitude, hub.latitude, hub.longitude)
        if best_miles is None or miles < best_miles:
            best, best_miles = hub, miles
    return best, None if best_miles is None else round(best_miles, 1)


def _hub_warnings(hub, miles):
    if hub is None or miles > HUB_RANGE_MILES:
        return [
            {
                "code": "no_hub_in_range",
                "message": "No supply hub is within 1,000 miles of this store, so nothing can supply it yet.",
            }
        ]
    return []
