"""User Management Module services (LLD > User Management Module).

User service:           create_user_account, request_user_info, edit_user, delete_user,
                        update_staff_assignments, edit_own_profile
Authentication service: authenticate_user, end_session, set_user_frozen, accept_agreement
Recommendation service: get_preferences, set_preferences,
                        add_favorite_drink, remove_favorite_drink, get_favorite_drinks, rate_drink
Contracts for other apps: get_ratings_for

Every function takes the caller (a User, or None for a general user) and checks
permissions itself. Roles and store scope always come from the caller's account,
never from values the app sends.
"""

import uuid
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal

from django.conf import settings
from django.contrib.auth import password_validation
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Avg, Count
from django.utils import timezone

from catalog.models import Drink, Ingredient
from common import events
from common.encryption import email_hash
from common.errors import Conflict, InvalidInput, NotFound, NotPermitted
from common.sync import delete_synced

from . import roles
from .authentication import issue_login_token
from .models import FavoriteDrink, Node, Preference, Rating, Region, RevokedToken, StaffAssignment, Store, User
from .scope import is_staff_for_store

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
    # TODO(Sprint 2): SendConfirmationEmail() once email confirmation is built.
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


def request_user_info(caller, user_id):
    """LLD RequestUserInfo (Sprint 1: a user reads their own profile; staff scope comes in Sprint 2)."""
    if caller is None:
        raise NotPermitted("Please sign in.")
    if str(caller.id) != str(user_id) and caller.role != roles.SUPER_ADMIN:
        # TODO(Sprint 2): admins for the user's store may also read it (LLD RequestUserInfo).
        raise NotFound("User not found.")
    user = User.objects.filter(id=user_id, deleted_at__isnull=True).first()
    if user is None:
        raise NotFound("User not found.")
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
