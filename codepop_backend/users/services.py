"""User Management Module services (LLD > User Management Module).

User service:           create_user_account, request_user_info, edit_own_profile
Authentication service: authenticate_user, end_session, accept_agreement
Recommendation service: get_preferences, set_preferences,
                        add_favorite_drink, remove_favorite_drink, get_favorite_drinks
Contracts for other apps: get_ratings_for (stub until the rating table, Sprint 2)

Every function takes the caller (a User, or None for a general user) and checks
permissions itself. Roles and store scope always come from the caller's account,
never from values the app sends.
"""

from datetime import UTC, datetime

from django.conf import settings
from django.contrib.auth import password_validation
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from catalog.models import Drink, Ingredient
from common import events
from common.encryption import email_hash
from common.errors import Conflict, InvalidInput, NotFound, NotPermitted

from . import roles
from .authentication import issue_login_token
from .models import FavoriteDrink, Node, Preference, Region, RevokedToken, StaffAssignment, Store, User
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
        events.audit(caller, "create_staff_account", user.id, {"role": role})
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
    """LLD staff scope table: which roles need stores or a region."""
    stores, region = [], None
    if role in roles.STORE_SCOPED_ROLES:
        if not store_ids:
            raise InvalidInput("Pick at least one store for this role.", code="stores_required")
        stores = list(Store.objects.filter(id__in=store_ids, is_active=True))
        if len(stores) != len(set(store_ids)):
            raise InvalidInput("One of those stores was not found.", code="store_not_found")
    elif store_ids:
        raise InvalidInput("This role does not take stores.", code="stores_not_allowed")
    if role == roles.LOGISTICS_MANAGER:
        region = Region.objects.filter(id=region_id).first()
        if region is None:
            raise InvalidInput("Pick the region this logistics manager covers.", code="region_required")
    elif region_id:
        raise InvalidInput("Only logistics managers have a region.", code="region_not_allowed")
    return stores, region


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
            pref.delete()  # TODO(Sprint 2): tombstone for sync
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
    FavoriteDrink.objects.filter(user=caller, drink_id=drink_id).delete()  # TODO(Sprint 2): tombstone for sync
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
    for each id in `drink_ids` (every rated drink when None). `userRating` is `user`'s own rating,
    or None when `user` is None or has not rated the drink.

    Phase 0 stub: no ratings exist yet, so every drink reads as unrated.
    """
    # TODO(Sprint 2, Dev B): read the rating table.
    return {drink_id: {"averageRating": None, "ratingCount": 0, "userRating": None} for drink_id in drink_ids or ()}
