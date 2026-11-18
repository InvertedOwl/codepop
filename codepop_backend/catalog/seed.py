"""Seed data for the catalog app: ingredients from the CSVs, the menu, and store stock (step 20),
supply hub stock (step 64), and sample shipments (step 65). Steps 64-65 run after accounts (30)
and keep the first three steps as Phase 0 reserved them (common/tests/test_phase0_contracts.py)."""

import csv
import string
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

from common import seed_data as data
from common.seeding import get_or_save

from .models import Drink, DrinkIngredient, Ingredient, IngredientFlavorTag, Inventory, Shipment
from .pricing import CATEGORY_UNIT, price_drink, standard_amount
from .services import create_shipment, record_inventory_change, store_today, update_shipment_status

CSV_DIR = Path(__file__).resolve().parent / "data"


def _name(raw: str) -> str:
    return string.capwords(raw.strip())


def _tags(cell: str) -> list[str]:
    return [t.strip().lower() for t in (cell or "").split() if t.strip()]


def _read_csv(filename):
    with open(CSV_DIR / filename, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def seed_ingredients():
    ingredients = {}

    def add(name, category, flavors, pairs_syrup=(), pairs_soda=()):
        stock_qty, threshold = data.STARTING_STOCK[category]
        ing = get_or_save(
            Ingredient,
            {"name": name},
            category=category,
            unit=CATEGORY_UNIT[category],
            threshold_level=Decimal(threshold),
            allergens=data.ALLERGENS.get(name),
        )
        for tag_type, tags in (
            ("flavor", flavors),
            ("pairs_with_syrup", pairs_syrup),
            ("pairs_with_soda", pairs_soda),
        ):
            for tag in tags:
                get_or_save(IngredientFlavorTag, {"ingredient": ing, "tag_type": tag_type, "tag": tag})
        ingredients[name] = ing

    for row in _read_csv("sodas.csv"):
        flavors = _tags(row["type"]) + (["diet"] if row["calorie"].strip() == "diet" else [])
        add(_name(row["name"]), "soda", flavors, pairs_syrup=_tags(row["best-match-flavors"]))
    for row in _read_csv("syrups.csv"):
        add(_name(row["name"]), "syrup", _tags(row["type"]))
    for row in _read_csv("add_ins.csv"):
        category = "cream" if row["type"].strip() == "cream" else "add_in"
        add(
            _name(row["name"]),
            category,
            _tags(row["type"]),
            pairs_syrup=_tags(row["best-match-syrup"]),
            pairs_soda=_tags(row["best-match-soda"]),
        )
    return ingredients


def seed_menu(ingredients):
    drinks = {}
    for name, recipe in data.MENU_DRINKS:
        existing = Drink.objects.filter(name=name, source=Drink.MENU, is_active=True).first()
        if existing:
            drinks[name] = existing
            continue
        items = [(ingredients[ing_name], servings) for ing_name, servings in recipe]
        drink = Drink(
            name=name,
            source=Drink.MENU,
            size="medium",
            ice_level="medium",
            base_price=price_drink("medium", [ing.category for ing, _ in items]),
        )
        drink.save()
        for ing, servings in items:
            DrinkIngredient(
                drink=drink, ingredient=ing, amount=standard_amount(ing.category, "medium") * servings
            ).save()
        drinks[name] = drink
    return drinks


def seed_inventory(stores, ingredients):
    overrides = {(s, i): q for s, i, q in data.STOCK_OVERRIDES}
    for store in stores.values():
        for ing in ingredients.values():
            inv, created = Inventory.objects.get_or_create(
                store=store, ingredient=ing, defaults={"threshold_level": ing.threshold_level}
            )
            if created:
                qty = overrides.get((store.name, ing.name), data.STARTING_STOCK[ing.category][0])
                if qty:
                    record_inventory_change(inv, Decimal(qty), "restock")


def seed_catalog(ctx):
    ingredients = seed_ingredients()
    drinks = seed_menu(ingredients)
    seed_inventory(ctx["stores"], ingredients)
    ctx.update(ingredients=ingredients, drinks=drinks)


HUB_STOCK_MULTIPLE = 20  # a hub holds about 20 stores' starting stock of every item


def seed_hub_stock(ctx):
    """Step 64: every supply hub stocks every ingredient, so shipments have stock to move."""
    for hub in ctx["hubs"].values():
        for ing in ctx["ingredients"].values():
            inv, created = Inventory.objects.get_or_create(
                supply_hub=hub, ingredient=ing, defaults={"threshold_level": ing.threshold_level * HUB_STOCK_MULTIPLE}
            )
            if created:
                record_inventory_change(
                    inv, Decimal(data.STARTING_STOCK[ing.category][0] * HUB_STOCK_MULTIPLE), "restock"
                )


def seed_shipments(ctx):
    """Step 65 (after accounts, 30): one shipment to CodePop Logan Main in each status, made through
    the services so stock moves the same way it does in the app."""
    store = ctx["stores"]["CodePop Logan Main"]
    if Shipment.objects.filter(store=store).exists():
        return
    hub, users, ing = ctx["hubs"]["C"], ctx["users"], ctx["ingredients"]
    logistics, manager = users["logistics.c"], users["manager.loganmain"]
    today = store_today(store)

    def ship(items, days_ahead=0, **source):
        args = {"supply_hub_id": hub.id} if not source else source
        return create_shipment(
            logistics,
            store_id=store.id,
            scheduled_date=today + timedelta(days=days_ahead),
            items=[(ing[name].id, quantity) for name, quantity in items],
            **args,
        )["id"]

    ship([("Coke", 2000), ("Cherry", 120)], days_ahead=3)  # planned
    on_the_way = ship([("Vanilla", 300), ("Cream", 100)])  # in transit: the manager confirms it
    update_shipment_status(logistics, on_the_way, Shipment.IN_TRANSIT)
    arrived = ship([("Sprite", 1500)])
    update_shipment_status(logistics, arrived, Shipment.IN_TRANSIT)
    update_shipment_status(manager, arrived, Shipment.DELIVERED)
    canceled = ship([("Mango", 80)], days_ahead=1, local_supplier_name="Cache Valley Syrups")
    update_shipment_status(logistics, canceled, Shipment.CANCELED)


SEED_STEPS = [(20, seed_catalog), (64, seed_hub_stock), (65, seed_shipments)]
