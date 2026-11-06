"""Create the development / test dataset (Requirements > Test Data). Safe to run twice.

    python manage.py seed

Every account it creates uses the password in SEED_PASSWORD (.env).
"""

import csv
import string
from datetime import time
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from catalog.models import Drink, DrinkIngredient, Ingredient, IngredientFlavorTag, Inventory
from catalog.pricing import CATEGORY_UNIT, price_drink, standard_amount
from catalog.services import record_inventory_change
from common import seed_data as data
from users import roles
from users.models import FavoriteDrink, Node, Preference, Region, StaffAssignment, Store, StoreHours, SupplyHub, User

CSV_DIR = Path(__file__).resolve().parents[3] / "catalog" / "data"


def _name(raw: str) -> str:
    return string.capwords(raw.strip())


def _tags(cell: str) -> list[str]:
    return [t.strip().lower() for t in (cell or "").split() if t.strip()]


def _hhmm(value: str) -> time:
    h, m = value.split(":")
    return time(int(h), int(m))


class Command(BaseCommand):
    help = "Seed regions, hubs, stores, ingredients, menu drinks, inventory, and one account per role."

    def handle(self, *args, **options):
        password = settings.SEED_PASSWORD
        with transaction.atomic():
            regions, hubs = self.seed_regions_and_hubs()
            stores = self.seed_stores(regions)
            ingredients = self.seed_ingredients()
            drinks = self.seed_menu(ingredients)
            self.seed_inventory(stores, ingredients)
            self.seed_accounts(password, regions, stores, ingredients, drinks)
        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {len(regions)} regions, {len(hubs)} hubs, {len(stores)} stores, "
                f"{len(ingredients)} ingredients, {len(drinks)} menu drinks."
            )
        )
        self.stdout.write("Accounts use the password from SEED_PASSWORD. Try username 'customer' or 'superadmin'.")

    # -- locations -----------------------------------------------------------
    def seed_regions_and_hubs(self):
        regions, hubs = {}, {}
        for letter, (name, address, tz, lat, lng) in data.HUBS.items():
            regions[letter] = _get_or_save(Region, {"name": letter})
            hubs[letter] = _get_or_save(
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
        return regions, hubs

    def seed_stores(self, regions):
        stores = {}
        rows = [("C", row) for row in data.REGION_C_STORES]
        rows += [(letter, row) for letter, group in data.NEIGHBOR_STORES.items() for row in group]
        for index, (letter, (name, address, tz, lat, lng)) in enumerate(rows):
            store = _get_or_save(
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
                _get_or_save(
                    StoreHours,
                    {"store": store, "day_of_week": day},
                    open_time=_hhmm(open_at),
                    close_time=_hhmm(close_at),
                )
        return stores

    # -- catalog -------------------------------------------------------------
    def seed_ingredients(self):
        ingredients = {}

        def add(name, category, flavors, pairs_syrup=(), pairs_soda=()):
            stock_qty, threshold = data.STARTING_STOCK[category]
            ing = _get_or_save(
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
                    _get_or_save(IngredientFlavorTag, {"ingredient": ing, "tag_type": tag_type, "tag": tag})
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

    def seed_menu(self, ingredients):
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

    def seed_inventory(self, stores, ingredients):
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

    # -- accounts ------------------------------------------------------------
    def seed_accounts(self, password, regions, stores, ingredients, drinks):
        home = stores[data.REGION_C_STORES[0][0]]

        def account(username, role, home_store, region=None):
            user = User.objects.filter(username=username).first()
            if user:
                return user
            return User.objects.create_user(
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

        account("superadmin", roles.SUPER_ADMIN, home)
        admin = account("admin.logan", roles.ADMIN, home)
        _get_or_save(StaffAssignment, {"user": admin, "store": home})

        for store in stores.values():
            slug = store.name.removeprefix("CodePop ").lower().replace(" ", "").replace(".", "")
            manager = account(f"manager.{slug}", roles.MANAGER, store)
            _get_or_save(StaffAssignment, {"user": manager, "store": store})

        for letter, region in regions.items():
            account(f"logistics.{letter.lower()}", roles.LOGISTICS_MANAGER, home, region=region)

        repair = account("repair.c", roles.REPAIR_STAFF, home)
        for store in stores.values():
            if store.region_id == regions["C"].id:
                _get_or_save(StaffAssignment, {"user": repair, "store": store})

        customer = account("customer", roles.ACCOUNT_USER, home)
        for ing_name, kind in (("Vanilla", "like"), ("Coconut", "like"), ("Cherry", "like"), ("Lavender", "dislike")):
            _get_or_save(Preference, {"user": customer, "ingredient": ingredients[ing_name]}, preference_type=kind)
        _get_or_save(FavoriteDrink, {"user": customer, "drink": drinks["Dirty Dr. Pepper"]})


def _get_or_save(model, lookup: dict, **defaults):
    """get_or_create that goes through Model.save(), so sync fields and deterministic ids are set."""
    obj = model.objects.filter(**lookup).first()
    if obj is None:
        obj = model(**lookup, **defaults)
        obj.save()
    return obj


def _read_csv(filename):
    with open(CSV_DIR / filename, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))
