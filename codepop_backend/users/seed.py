"""Seed data for the users app: locations (step 10) and one account per role (step 30)."""

from datetime import time
from decimal import Decimal

from django.conf import settings
from django.utils import timezone

from common import seed_data as data
from common.errors import InvalidInput
from common.seeding import get_or_save

from . import keys, roles
from .models import FavoriteDrink, Node, Preference, Region, StaffAssignment, Store, StoreHours, SupplyHub, User


def _hhmm(value: str) -> time:
    h, m = value.split(":")
    return time(int(h), int(m))


def seed_locations(ctx):
    """Regions, supply hubs, stores, store hours and their nodes. The first store is this node."""
    regions, hubs = {}, {}
    for letter, (name, address, tz, lat, lng) in data.HUBS.items():
        regions[letter] = get_or_save(Region, {"name": letter})
        hubs[letter] = get_or_save(
            SupplyHub,
            {"name": name},
            region=regions[letter],
            address=address,
            time_zone=tz,
            latitude=Decimal(lat),
            longitude=Decimal(lng),
        )
        if not Node.objects.filter(supply_hub=hubs[letter]).exists():
            Node(supply_hub=hubs[letter], public_key="dev-placeholder-key").save()

    stores = {}
    rows = [("C", row) for row in data.REGION_C_STORES]
    rows += [(letter, row) for letter, group in data.NEIGHBOR_STORES.items() for row in group]
    for index, (letter, (name, address, tz, lat, lng)) in enumerate(rows):
        store = get_or_save(
            Store,
            {"name": name},
            region=regions[letter],
            address=address,
            time_zone=tz,
            latitude=Decimal(lat),
            longitude=Decimal(lng),
        )
        stores[name] = store
        if not Node.objects.filter(store=store).exists():
            node = Node(store=store, public_key="dev-placeholder-key")
            if index == 0 and not Node.objects.filter(id=settings.NODE_ID).exists():
                node.id = settings.NODE_ID  # the first store is this node
            node.save()
        hours = data.SPECIAL_HOURS.get(name, {day: data.DEFAULT_HOURS for day in range(7)})
        for day, (open_at, close_at) in hours.items():
            get_or_save(
                StoreHours,
                {"store": store, "day_of_week": day},
                open_time=_hhmm(open_at),
                close_time=_hhmm(close_at),
            )
    _write_this_node_key()
    ctx.update(regions=regions, hubs=hubs, stores=stores)


def _write_this_node_key():
    """Give this node's row its real public key (from its key file), replacing the placeholder. Other nodes
    keep "dev-placeholder-key": their private keys live on their own machines, not here."""
    node = Node.objects.filter(id=settings.NODE_ID).first()
    if node is None:
        return
    public_key = keys.public_key_pem()
    if node.public_key != public_key and keys.public_key_for(node.id) is not None:
        try:
            keys.normalize_public_key(node.public_key)
        except InvalidInput:
            node.public_key = public_key  # a placeholder: replace it
            node.save()


def seed_accounts(ctx):
    """One account per role, staff assignments, and the demo customer's preferences and favorite."""
    password, regions, stores = ctx["password"], ctx["regions"], ctx["stores"]
    ingredients, drinks = ctx["ingredients"], ctx["drinks"]
    home = stores[data.REGION_C_STORES[0][0]]
    users = ctx.setdefault("users", {})

    def account(username, role, home_store, region=None):
        user = User.objects.filter(username=username).first()
        if user is None:
            user = User.objects.create_user(
                username,
                password,
                name=username.replace(".", " ").title(),
                email=f"{username}@codepop.test",
                home_store=home_store,
                role=role,
                region=region,
                agreement_version=settings.ACCOUNT_AGREEMENT_VERSION,
                agreement_accepted_at=timezone.now(),
            )
        users[username] = user
        return user

    account("superadmin", roles.SUPER_ADMIN, home)
    admin = account("admin.logan", roles.ADMIN, home)
    get_or_save(StaffAssignment, {"user": admin, "store": home})

    for store in stores.values():
        slug = store.name.removeprefix("CodePop ").lower().replace(" ", "").replace(".", "")
        manager = account(f"manager.{slug}", roles.MANAGER, store)
        get_or_save(StaffAssignment, {"user": manager, "store": store})

    for letter, region in regions.items():
        account(f"logistics.{letter.lower()}", roles.LOGISTICS_MANAGER, home, region=region)

    repair = account("repair.c", roles.REPAIR_STAFF, home)
    for store in stores.values():
        if store.region_id == regions["C"].id:
            get_or_save(StaffAssignment, {"user": repair, "store": store})

    customer = account("customer", roles.ACCOUNT_USER, home)
    for ing_name, kind in (("Vanilla", "like"), ("Coconut", "like"), ("Cherry", "like"), ("Lavender", "dislike")):
        get_or_save(Preference, {"user": customer, "ingredient": ingredients[ing_name]}, preference_type=kind)
    get_or_save(FavoriteDrink, {"user": customer, "drink": drinks["Dirty Dr. Pepper"]})


SEED_STEPS = [(10, seed_locations), (30, seed_accounts)]
