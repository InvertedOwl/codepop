"""Soda Catalog Module services (LLD > Soda Catalog Module).

Product service:        get_menu, get_ingredients, load_drinks
Customization service:  create_custom_drink
Inventory service:      check_inventory, record_inventory_change, required_ingredients
"""

import uuid
from collections import defaultdict
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.db.models import Prefetch, Sum
from django.utils import timezone

from common.errors import InvalidInput, NotFound
from users.models import Store
from users.scope import is_staff_for_store

from .models import Drink, DrinkIngredient, Ingredient, Inventory, InventoryUsage
from .pricing import price_drink

CATEGORIES = [c for c, _ in Ingredient.CATEGORY_CHOICES]


def get_active_store(store_id) -> Store:
    store = Store.objects.filter(id=store_id, is_active=True).first() if store_id else None
    if store is None:
        raise NotFound("That store was not found or is closed for good.", code="store_not_found")
    return store


# ---------------------------------------------------------------------------
# Product service
# ---------------------------------------------------------------------------
def _drinks_queryset():
    return Drink.objects.prefetch_related(
        Prefetch(
            "ingredients",
            queryset=DrinkIngredient.objects.select_related("ingredient").order_by("ingredient__category"),
        )
    )


def drink_to_dict(drink, available=None, missing=None):
    data = {
        "id": drink.id,
        "name": drink.name,
        "source": drink.source,
        "size": drink.size,
        "iceLevel": drink.ice_level,
        "basePrice": drink.base_price,
        "averageRating": None,  # TODO(Sprint 2): from the rating table
        "ratingCount": 0,
        "ingredients": [
            {
                "ingredientId": di.ingredient_id,
                "name": di.ingredient.name,
                "category": di.ingredient.category,
                "amount": di.amount,
                "unit": di.ingredient.unit,
            }
            for di in drink.ingredients.all()
        ],
    }
    if available is not None:
        data["isAvailable"] = available
        data["missingIngredientIds"] = sorted(missing or [], key=str)
    return data


def load_drinks(drink_ids, store_id=None):
    """Drinks in the order given, as GetMenu() entries. Unknown ids are skipped."""
    drinks = {d.id: d for d in _drinks_queryset().filter(id__in=drink_ids)}
    ordered = [drinks[i] for i in drink_ids if i in drinks]
    return _with_availability(ordered, store_id)


def get_menu(store_id=None, drink_ids=None):
    """LLD GetMenu: active menu drinks (or the given drinks), marked available at the store if one is given."""
    if store_id:
        get_active_store(store_id)
    qs = _drinks_queryset().filter(is_active=True)
    qs = qs.filter(id__in=drink_ids) if drink_ids else qs.filter(source=Drink.MENU)
    return _with_availability(list(qs.order_by("name")), store_id)


def _with_availability(drinks, store_id):
    if not store_id:
        return [drink_to_dict(d) for d in drinks]
    stock = _stock_by_ingredient(store_id)
    result = []
    for drink in drinks:
        missing = [di.ingredient_id for di in drink.ingredients.all() if stock.get(di.ingredient_id, 0) <= 0]
        result.append(drink_to_dict(drink, available=not missing, missing=missing))
    return result


def get_ingredients(store_id=None, category=None):
    """LLD GetIngredients: active ingredients grouped by category, with availability at a store."""
    if category and category not in CATEGORIES:
        raise InvalidInput("Category must be soda, syrup, cream, or add_in.", code="category_invalid")
    if store_id:
        get_active_store(store_id)
    qs = Ingredient.objects.filter(is_active=True).order_by("name")
    if category:
        qs = qs.filter(category=category)
    stock = _stock_by_ingredient(store_id) if store_id else None
    grouped = {c: [] for c in ([category] if category else CATEGORIES)}
    for ing in qs:
        item = {"id": ing.id, "name": ing.name, "category": ing.category, "unit": ing.unit, "allergens": ing.allergens}
        if stock is not None:
            item["isAvailable"] = stock.get(ing.id, 0) > 0
        grouped[ing.category].append(item)
    return grouped


# ---------------------------------------------------------------------------
# Customization service
# ---------------------------------------------------------------------------
@transaction.atomic
def create_custom_drink(caller, *, size, ice_level, ingredients, name=None, source=Drink.MANUAL):
    """LLD CreateCustomDrink. `ingredients` is [(ingredient_id, amount)]. The price is set here, never by the app."""
    if size not in Drink.SIZES:
        raise InvalidInput("Size must be small, medium, or large.", code="size_invalid")
    if ice_level not in Drink.ICE_LEVELS:
        raise InvalidInput("Ice must be none, light, medium, or heavy.", code="ice_invalid")
    if source not in (Drink.MANUAL, Drink.AI_GENERATED):
        raise InvalidInput("Source must be manual or ai_generated.", code="source_invalid")
    if not ingredients:
        raise InvalidInput("Add at least one soda.", code="no_soda")

    amounts = {}
    for ingredient_id, amount in ingredients:
        key = str(ingredient_id)
        if key in amounts:
            raise InvalidInput("Each ingredient can only be listed once.", code="duplicate_ingredient")
        try:
            amounts[key] = Decimal(str(amount))
        except (InvalidOperation, TypeError) as exc:
            raise InvalidInput("Ingredient amounts must be numbers.", code="amount_invalid") from exc
        if amounts[key] <= 0:
            raise InvalidInput("Ingredient amounts must be greater than zero.", code="amount_invalid")

    found = {str(i.id): i for i in Ingredient.objects.filter(id__in=amounts, is_active=True)}
    if len(found) != len(amounts):
        raise InvalidInput("One of those ingredients is not on the menu anymore.", code="ingredient_not_found")
    ordered = sorted(found.values(), key=lambda i: CATEGORIES.index(i.category))
    sodas = [i for i in ordered if i.category == Ingredient.SODA]
    if not sodas:
        raise InvalidInput("Add at least one soda.", code="no_soda")

    if not name:
        syrups = [i for i in ordered if i.category == Ingredient.SYRUP]
        name = " + ".join([sodas[0].name] + [s.name for s in syrups[:1]])
    drink = Drink(
        name=name.strip()[:100],
        source=source,
        created_by=caller,
        size=size,
        ice_level=ice_level,
        base_price=price_drink(size, [i.category for i in ordered]),
    )
    drink.save()
    for ing in ordered:
        DrinkIngredient(drink=drink, ingredient=ing, amount=amounts[str(ing.id)]).save()
    return load_drinks([drink.id])[0]


# ---------------------------------------------------------------------------
# Inventory service
# ---------------------------------------------------------------------------
def _stock_by_ingredient(store_id):
    return dict(Inventory.objects.filter(store_id=store_id).values_list("ingredient_id", "quantity"))


def required_ingredients(items):
    """Total amount of each ingredient needed for [(drink, quantity)]."""
    needed = defaultdict(Decimal)
    for drink, quantity in items:
        for di in drink.ingredients.all():
            needed[di.ingredient_id] += di.amount * quantity
    return needed


def check_inventory(caller, store_id, ingredient_ids=None, drink_ids=None):
    """LLD CheckInventory. Quantities and thresholds only go to staff for the store."""
    store = get_active_store(store_id)
    from users import roles

    staff = caller is not None and caller.role in roles.ANALYTICS_ROLES and is_staff_for_store(caller, store.id)
    rows = Inventory.objects.filter(store=store).select_related("ingredient")
    if ingredient_ids:
        rows = rows.filter(ingredient_id__in=ingredient_ids)
    by_ingredient = {inv.ingredient_id: inv for inv in rows}

    ingredients = []
    wanted = [uuid.UUID(str(i)) for i in ingredient_ids] if ingredient_ids else list(by_ingredient)
    names = dict(Ingredient.objects.filter(id__in=wanted).values_list("id", "name"))
    for ingredient_id in wanted:
        inv = by_ingredient.get(ingredient_id)
        item = {"ingredientId": ingredient_id, "name": names.get(ingredient_id), "inStock": bool(inv and inv.in_stock)}
        if staff:
            item.update(
                quantity=inv.quantity if inv else Decimal("0"),
                thresholdLevel=inv.threshold_level if inv else None,
                isLow=bool(inv is None or inv.is_low),
                lastUpdated=inv.last_updated if inv else None,
                predictedRunOutDate=None,  # TODO(Sprint 2): from supplyForecast
            )
        ingredients.append(item)

    drinks_qs = _drinks_queryset().filter(is_active=True)
    drinks_qs = drinks_qs.filter(id__in=drink_ids) if drink_ids else drinks_qs.filter(source=Drink.MENU)
    stock = _stock_by_ingredient(store.id)
    drinks = []
    for drink in drinks_qs:
        missing = [di.ingredient_id for di in drink.ingredients.all() if stock.get(di.ingredient_id, 0) <= 0]
        drinks.append({"drinkId": drink.id, "canBeMade": not missing, "missingIngredientIds": missing})
    return {"storeId": store.id, "ingredients": ingredients, "drinks": drinks}


@transaction.atomic
def record_inventory_change(inventory, change_amount, reason, *, order=None, shipment_id=None):
    """Add an InventoryUsage row and update the inventory's cached quantity.

    This is the only supported way to change stock (LLD: inventory.quantity is a
    cache of the sum of its inventoryUsage rows).
    """
    usage = InventoryUsage(
        inventory=inventory, change_amount=Decimal(change_amount), reason=reason, order=order, shipment_id=shipment_id
    )
    usage.save()
    refresh_inventory_quantity(inventory)
    return usage


def refresh_inventory_quantity(inventory):
    total = inventory.usage.aggregate(total=Sum("change_amount"))["total"] or Decimal("0")
    inventory.quantity = total
    inventory.last_updated = timezone.now()
    inventory.save(update_fields=["quantity", "last_updated"])
    return inventory
