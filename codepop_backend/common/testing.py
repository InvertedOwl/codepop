"""Small factories shared by every module's tests.

    world = make_world()          # region, store (this node), open all day, ingredients, stock
    user = make_user(world.store)

Kept deliberately simple: plain functions that create real rows, so a test
reads top to bottom without fixture files.
"""

from dataclasses import dataclass, field
from datetime import time
from decimal import Decimal

from django.conf import settings
from django.db import transaction

from catalog.models import Drink, DrinkIngredient, Ingredient, IngredientFlavorTag, Inventory
from users import roles
from users.models import Node, Region, Store, StoreHours, User

ALL_DAY = (time(0, 0), time(23, 59, 59, 999999))
TEST_PASSWORD = "Sup3r-Secret-pass!"


@dataclass
class World:
    region: Region
    store: Store
    ingredients: dict = field(default_factory=dict)
    drinks: dict = field(default_factory=dict)


def make_store(name="Logan Main", region=None, *, hours=ALL_DAY, lat="41.737", lng="-111.834"):
    """Create a store and its node. The first store created becomes 'this' node (settings.NODE_ID)."""
    with transaction.atomic():
        if region is None:
            region, _ = Region.objects.get_or_create(name="C")
        store = Store(
            name=name,
            region=region,
            address=f"1 Main St, {name}",
            time_zone="America/Denver",
            latitude=lat,
            longitude=lng,
        )
        store.save()
        node = Node(store=store, public_key="test-key")
        if not Node.objects.filter(id=settings.NODE_ID).exists():
            node.id = settings.NODE_ID
        node.save()
        if hours:
            for day in range(7):
                StoreHours(store=store, day_of_week=day, open_time=hours[0], close_time=hours[1]).save()
    return store


def make_ingredient(name, category, *, flavors=(), pairs_syrup=(), pairs_soda=(), unit=None):
    ing = Ingredient(
        name=name, category=category, unit=unit or ("oz" if category == "soda" else "pump"), threshold_level=5
    )
    ing.save()
    for tag_type, tags in (("flavor", flavors), ("pairs_with_syrup", pairs_syrup), ("pairs_with_soda", pairs_soda)):
        for tag in tags:
            IngredientFlavorTag(ingredient=ing, tag_type=tag_type, tag=tag).save()
    return ing


def stock(store, ingredient, quantity=100):
    from catalog.services import record_inventory_change

    inv, _ = Inventory.objects.get_or_create(
        store=store, ingredient=ingredient, defaults={"threshold_level": ingredient.threshold_level}
    )
    if quantity:
        record_inventory_change(inv, Decimal(quantity), "restock")
    return inv


def make_drink(name, ingredients, *, price="3.00", source="menu", size="medium", ice="medium", created_by=None):
    drink = Drink(name=name, source=source, size=size, ice_level=ice, base_price=Decimal(price), created_by=created_by)
    drink.save()
    for ing, amount in ingredients:
        DrinkIngredient(drink=drink, ingredient=ing, amount=Decimal(amount)).save()
    return drink


def make_world(stocked=True) -> World:
    store = make_store()
    world = World(region=store.region, store=store)
    world.ingredients = {
        "coke": make_ingredient("Coke", "soda", flavors=["cola"], pairs_syrup=["fruit", "dessert", "spice"]),
        "sprite": make_ingredient("Sprite", "soda", flavors=["citrus"], pairs_syrup=["fruit", "candy"]),
        "vanilla": make_ingredient("Vanilla", "syrup", flavors=["dessert", "warm"]),
        "cherry": make_ingredient("Cherry", "syrup", flavors=["fruit", "other", "cool"]),
        "lime": make_ingredient("Lime", "syrup", flavors=["fruit", "citrus", "cool"]),
        "cream": make_ingredient(
            "Cream", "cream", flavors=["cream"], pairs_syrup=["fruit", "dessert"], pairs_soda=["cola"], unit="oz"
        ),
    }
    if stocked:
        for ing in world.ingredients.values():
            stock(store, ing)
    i = world.ingredients
    world.drinks = {
        "dirty_coke": make_drink("Dirty Coke", [(i["coke"], 12), (i["vanilla"], 2), (i["cream"], 1)], price="3.50"),
        "cherry_sprite": make_drink("Cherry Sprite", [(i["sprite"], 12), (i["cherry"], 2)], price="3.00"),
    }
    return world


def make_user(store, username="alice", role=roles.ACCOUNT_USER, **extra):
    extra.setdefault("agreement_version", settings.ACCOUNT_AGREEMENT_VERSION)
    from django.utils import timezone

    extra.setdefault("agreement_accepted_at", timezone.now())
    return User.objects.create_user(
        username,
        TEST_PASSWORD,
        name=username.title(),
        email=f"{username}@example.com",
        home_store=store,
        role=role,
        **extra,
    )
