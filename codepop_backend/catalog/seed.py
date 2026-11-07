"""Seed data for the catalog app (step 20): ingredients from the CSVs, the menu, and stock."""

import csv
import string
from decimal import Decimal
from pathlib import Path

from common import seed_data as data
from common.seeding import get_or_save

from .models import Drink, DrinkIngredient, Ingredient, IngredientFlavorTag, Inventory
from .pricing import CATEGORY_UNIT, price_drink, standard_amount
from .services import record_inventory_change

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


SEED_STEPS = [(20, seed_catalog)]
