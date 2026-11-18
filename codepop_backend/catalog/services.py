"""Soda Catalog Module services (LLD > Soda Catalog Module).

Product service:        get_menu, get_ingredients, load_drinks
Customization service:  create_custom_drink
Inventory service:      check_inventory, update_inventory, check_forecasted_shortages, create_shipment,
                        update_shipment_status, request_supplies, record_inventory_change, required_ingredients
Dashboard reads:        get_supply_locations, get_hub_inventory, get_shipments (not LLD functions)
"""

import logging
import uuid
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo

from django.db import transaction
from django.db.models import Prefetch, Q, Sum
from django.utils import timezone

from common import events
from common.errors import Conflict, InvalidInput, NotFound, NotPermitted, ServiceError
from common.geo import haversine_miles
from notifications import services as notifications
from users import roles
from users.models import Store, SupplyHub, User
from users.scope import admins_for, is_staff_for_store, managers_for, stores_for
from users.services import get_ratings_for

from .models import Drink, DrinkIngredient, Ingredient, Inventory, InventoryUsage, Shipment, ShipmentItem
from .pricing import price_drink

logger = logging.getLogger("codepop.catalog")

CATEGORIES = [c for c, _ in Ingredient.CATEGORY_CHOICES]
REASONS = [r for r, _ in InventoryUsage.REASON_CHOICES]
STAFF_REASONS = (InventoryUsage.RESTOCK, InventoryUsage.WASTE, InventoryUsage.CORRECTION)
OUTFLOW_REASONS = (InventoryUsage.ORDER, InventoryUsage.SHIPMENT_OUT, InventoryUsage.WASTE)
INFLOW_REASONS = (InventoryUsage.SHIPMENT_IN, InventoryUsage.RESTOCK)
SHIPMENT_REASONS = (InventoryUsage.SHIPMENT_IN, InventoryUsage.SHIPMENT_OUT)
SHIPMENT_TRANSITIONS = {
    Shipment.PLANNED: {Shipment.IN_TRANSIT, Shipment.CANCELED},
    Shipment.IN_TRANSIT: {Shipment.DELIVERED},
}
MAX_HUB_DISTANCE_MILES = 1000
MAX_SUPPLY_REQUEST_ITEMS = 50
MAX_SUPPLY_REQUEST_NOTES = 500
MAX_QUANTITY = Decimal("99999999.99")  # NUMERIC(10, 2)
CENT = Decimal("0.01")


def get_active_store(store_id) -> Store:
    store = Store.objects.filter(id=as_uuid(store_id), is_active=True).first() if store_id else None
    if store is None:
        raise NotFound("That store was not found or is closed for good.", code="store_not_found")
    return store


def store_today(store) -> date:
    """Today's date at the store. LLD dates such as scheduledDate and neededBy are the store's local date."""
    return timezone.now().astimezone(ZoneInfo(store.time_zone)).date()


def as_uuid(value):
    """`value` as a UUID, or None when it isn't one (so lookups find nothing instead of raising)."""
    try:
        return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))
    except (ValueError, TypeError, AttributeError):
        return None


def as_date(value, code="date_invalid") -> date:
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value))
    except (TypeError, ValueError) as exc:
        raise InvalidInput("Dates must look like 2026-11-30.", code=code) from exc


def as_quantity(value, code="quantity_invalid") -> Decimal:
    """A NUMERIC(10, 2) amount of an ingredient. Raises InvalidInput if it isn't one."""
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise InvalidInput("Quantities must be numbers.", code=code) from exc
    if not amount.is_finite() or abs(amount) > MAX_QUANTITY or amount != amount.quantize(CENT):
        raise InvalidInput("Quantities can have at most two decimal places and must be under 100,000,000.", code=code)
    return amount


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


def drink_to_dict(drink, available=None, missing=None, rating=None):
    """One GetMenu() entry. `rating` is this drink's entry from users.services.get_ratings_for()."""
    rating = rating or {}
    data = {
        "id": drink.id,
        "name": drink.name,
        "source": drink.source,
        "size": drink.size,
        "iceLevel": drink.ice_level,
        "basePrice": drink.base_price,
        "averageRating": rating.get("averageRating"),
        "ratingCount": rating.get("ratingCount", 0),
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
    """GetMenu() entries for `drinks`, with ratings (step 4) and, for a store, availability (step 3)."""
    ratings = get_ratings_for(drink_ids=[d.id for d in drinks]) if drinks else {}
    if not store_id:
        return [drink_to_dict(d, rating=ratings.get(d.id)) for d in drinks]
    stock = _stock_by_ingredient(store_id)
    result = []
    for drink in drinks:
        missing = [di.ingredient_id for di in drink.ingredients.all() if stock.get(di.ingredient_id, 0) <= 0]
        result.append(drink_to_dict(drink, available=not missing, missing=missing, rating=ratings.get(drink.id)))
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
    staff = caller is not None and caller.role in roles.ANALYTICS_ROLES and is_staff_for_store(caller, store.id)
    rows = Inventory.objects.filter(store=store).select_related("ingredient")
    if ingredient_ids:
        rows = rows.filter(ingredient_id__in=ingredient_ids)
    by_ingredient = {inv.ingredient_id: inv for inv in rows}

    ingredients = []
    wanted = [uuid.UUID(str(i)) for i in ingredient_ids] if ingredient_ids else list(by_ingredient)
    details = {i.id: i for i in Ingredient.objects.filter(id__in=wanted)}
    run_out = {}
    if staff:  # step 4: from the store's latest SupplyForecast run
        from forecasting.services import predicted_run_out_dates  # forecasting imports this module

        quantities = {i: (by_ingredient[i].quantity if i in by_ingredient else Decimal("0")) for i in wanted}
        run_out = predicted_run_out_dates(store, quantities)
    for ingredient_id in wanted:
        inv = by_ingredient.get(ingredient_id)
        ingredient = details.get(ingredient_id)
        item = {
            "ingredientId": ingredient_id,
            "name": getattr(ingredient, "name", None),
            "inStock": bool(inv and inv.in_stock),
        }
        if staff:
            item.update(
                category=getattr(ingredient, "category", None),
                unit=getattr(ingredient, "unit", None),
                quantity=inv.quantity if inv else Decimal("0"),
                thresholdLevel=inv.threshold_level if inv else None,
                isLow=bool(inv is None or inv.is_low),
                lastUpdated=inv.last_updated if inv else None,
                predictedRunOutDate=run_out.get(ingredient_id),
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
def record_inventory_change(inventory, change_amount, reason, *, order=None, order_id=None, shipment_id=None):
    """Add an InventoryUsage row and update the inventory's cached quantity.

    This is the only supported way to change stock (LLD: inventory.quantity is a
    cache of the sum of its inventoryUsage rows). When store stock falls to its threshold
    level or runs out, the store's managers and admins are told (LLD UpdateInventory step 5),
    whatever the reason, so order usage raises the alert too.
    """
    usage = InventoryUsage(
        inventory=inventory,
        change_amount=Decimal(change_amount),
        reason=reason,
        shipment_id=shipment_id,
        **({"order": order} if order is not None else {"order_id": order_id}),
    )
    usage.save()
    refresh_inventory_quantity(inventory)
    _alert_if_stock_dropped(inventory, before=inventory.quantity - usage.change_amount)
    return usage


def refresh_inventory_quantity(inventory):
    total = inventory.usage.aggregate(total=Sum("change_amount"))["total"] or Decimal("0")
    inventory.quantity = total
    inventory.last_updated = timezone.now()
    inventory.save(update_fields=["quantity", "last_updated"])
    return inventory


def inventory_to_dict(inventory):
    return {
        "id": inventory.id,
        "ingredientId": inventory.ingredient_id,
        "storeId": inventory.store_id,
        "supplyHubId": inventory.supply_hub_id,
        "quantity": inventory.quantity,
        "thresholdLevel": inventory.threshold_level,
        "isLow": inventory.is_low,
        "lastUpdated": inventory.last_updated,
    }


# --- who may do what, and who hears about it --------------------------------------------------
def _is_super_admin(caller) -> bool:
    return caller is not None and caller.role == roles.SUPER_ADMIN


def _is_store_staff(caller, store) -> bool:
    """A manager or admin for the store, or a super_admin."""
    if caller is None:
        return False
    if caller.role == roles.SUPER_ADMIN:
        return True
    return caller.role in (roles.MANAGER, roles.ADMIN) and is_staff_for_store(caller, store.id)


def _is_logistics_for(caller, *region_ids) -> bool:
    """A logistics_manager whose region is one of `region_ids`."""
    return caller is not None and caller.role == roles.LOGISTICS_MANAGER and caller.region_id in set(region_ids)


def _store_managers_and_admins(store) -> list:
    return list(managers_for(store)) + list(admins_for(store))


def _logistics_managers_for(region_id) -> list:
    # TODO(Sprint 2, Dev B): use a users.scope.logistics_managers_for(region) contract once it exists.
    return list(
        User.objects.filter(
            role=roles.LOGISTICS_MANAGER, region_id=region_id, deleted_at__isnull=True, is_frozen=False
        ).order_by("username")
    )


def _super_admins() -> list:
    # TODO(Sprint 2, Dev B): use a users.scope helper for super_admins once it exists.
    return list(User.objects.filter(role=roles.SUPER_ADMIN, deleted_at__isnull=True, is_frozen=False))


def _notify(recipients, type_, message, **kwargs) -> int:
    """notify() for staff alerts; nobody to tell (e.g. a store with no manager yet) is not an error."""
    recipients = list(recipients)
    if recipients:
        notifications.notify(recipients, type_, message, **kwargs)
    return len(recipients)


def _alert_if_stock_dropped(inventory, before):
    """LLD UpdateInventory step 5. Supply hub stock has no store staff, so it raises no alert."""
    after = inventory.quantity
    if inventory.store_id is None or after >= before:
        return
    ingredient = inventory.ingredient
    if before > 0 >= after:
        message = f"{ingredient.name} is out of stock. Drinks that use it are off the menu until it is restocked."
    elif before > inventory.threshold_level >= after:
        message = (
            f"{ingredient.name} is running low: {after} {ingredient.unit} left "
            f"(low-stock level {inventory.threshold_level})."
        )
    else:
        return
    store = inventory.store
    _notify(
        _store_managers_and_admins(store),
        notifications.LOW_STOCK,
        message,
        store=store,
        inventory=inventory,
        ingredients=[ingredient],
    )


def _parse_items(items, *, max_items=None):
    """Check [(ingredient_id, quantity)] for a shipment or supply request; returns [(Ingredient, Decimal)]."""
    items = list(items or [])
    if not items:
        raise InvalidInput("Add at least one item.", code="no_items")
    if max_items and len(items) > max_items:
        raise InvalidInput(f"A request can list at most {max_items} items.", code="too_many_items")
    quantities = {}
    for ingredient_id, quantity in items:
        key = as_uuid(ingredient_id)
        if key is None:
            raise NotFound("One of those supply items was not found.", code="ingredient_not_found")
        if key in quantities:
            raise InvalidInput("Each item can only be listed once.", code="duplicate_ingredient")
        amount = as_quantity(quantity)
        if amount <= 0:
            raise InvalidInput("Quantities must be greater than zero.", code="quantity_invalid")
        quantities[key] = amount
    found = {i.id: i for i in Ingredient.objects.filter(id__in=quantities, is_active=True)}
    if len(found) != len(quantities):
        raise NotFound("One of those supply items was not found or is no longer used.", code="ingredient_not_found")
    return [(found[key], amount) for key, amount in quantities.items()]


# --- UpdateInventory ---------------------------------------------------------------------------
def update_inventory(caller, *, ingredient_id, change_amount, reason, store_id=None):
    """LLD UpdateInventory, as store staff call it: `restock`, `waste`, and `correction`.

    `order` is recorded by the Order service, and `shipment_in` / `shipment_out` by
    update_shipment_status(). Those reasons go through apply_inventory_change() and are refused here.
    """
    if reason not in REASONS:
        raise InvalidInput(
            "Reason must be order, shipment_in, shipment_out, restock, waste, or correction.", code="reason_invalid"
        )
    if reason not in STAFF_REASONS:
        raise NotPermitted("Stock used by orders and moved by shipments is recorded automatically.")
    if not store_id:
        raise InvalidInput("Choose the store whose stock changed.", code="store_required")
    store = get_active_store(store_id)
    if not _is_store_staff(caller, store):
        raise NotPermitted("Only the store's managers and admins can change its stock.")
    return apply_inventory_change(
        caller, ingredient_id=ingredient_id, change_amount=change_amount, reason=reason, store_id=store.id
    )


@transaction.atomic
def apply_inventory_change(
    actor, *, ingredient_id, change_amount, reason, store_id=None, order_id=None, shipment_id=None
):
    """LLD UpdateInventory steps 1-6, after the caller has been checked.

    update_inventory() checks staff callers; update_shipment_status() records `shipment_out` and
    `shipment_in`. Returns the updated Inventory row (inventory_to_dict).
    """
    if reason not in REASONS:
        raise InvalidInput(
            "Reason must be order, shipment_in, shipment_out, restock, waste, or correction.", code="reason_invalid"
        )
    amount = as_quantity(change_amount, code="change_amount_invalid")
    if amount == 0:
        raise InvalidInput("The change can't be zero.", code="change_amount_invalid")
    if reason in OUTFLOW_REASONS and amount > 0:
        raise InvalidInput(f"A {reason.replace('_', ' ')} change must be negative.", code="change_amount_invalid")
    if reason in INFLOW_REASONS and amount < 0:
        raise InvalidInput(f"A {reason.replace('_', ' ')} change must be positive.", code="change_amount_invalid")

    shipment = None
    if reason in SHIPMENT_REASONS:
        if not shipment_id:
            raise InvalidInput("Choose the shipment the stock moved on.", code="shipment_required")
        shipment = Shipment.objects.select_related("store", "supply_hub").filter(id=as_uuid(shipment_id)).first()
        if shipment is None:
            raise NotFound("That shipment was not found.", code="shipment_not_found")
        if reason == InventoryUsage.SHIPMENT_OUT and shipment.supply_hub_id is None:
            raise InvalidInput(
                "A shipment from a local supplier doesn't take stock from a supply hub.",
                code="shipment_out_local_supplier",
            )
        location = (
            {"store": shipment.store} if reason == InventoryUsage.SHIPMENT_IN else {"supply_hub": shipment.supply_hub}
        )
    else:
        if reason == InventoryUsage.ORDER and not order_id:
            raise InvalidInput("Stock used by an order needs the order.", code="order_required")
        if not store_id:
            raise InvalidInput("Choose the store whose stock changed.", code="store_required")
        location = {"store": get_active_store(store_id)}

    ingredient = Ingredient.objects.filter(id=as_uuid(ingredient_id)).first()
    if ingredient is None:
        raise NotFound("That supply item was not found.", code="ingredient_not_found")
    if shipment is not None and not shipment.items.filter(ingredient=ingredient).exists():
        raise InvalidInput(f"{ingredient.name} isn't on this shipment.", code="ingredient_not_on_shipment")

    inventory = Inventory.objects.select_for_update().filter(ingredient=ingredient, **location).first()
    if inventory is None:
        if reason not in (InventoryUsage.RESTOCK, InventoryUsage.SHIPMENT_IN):
            where = "The supply hub" if "supply_hub" in location else "This store"
            raise NotFound(f"{where} doesn't stock {ingredient.name}.", code="inventory_not_found")
        inventory = Inventory(ingredient=ingredient, threshold_level=ingredient.threshold_level, **location)
        inventory.save()

    record_inventory_change(inventory, amount, reason, order_id=order_id, shipment_id=getattr(shipment, "id", None))
    if reason in (InventoryUsage.WASTE, InventoryUsage.CORRECTION):
        events.audit(
            actor,
            f"inventory {reason}",
            inventory,
            details={"changeAmount": str(amount), "quantity": str(inventory.quantity)},
        )
    return inventory_to_dict(inventory)


# --- Shipments ---------------------------------------------------------------------------------
def shipment_to_dict(shipment, *, distance_miles=None, short_items=None):
    items = sorted(shipment.items.all(), key=lambda i: i.ingredient.name)  # prefetched by get_shipments()
    data = {
        "id": shipment.id,
        "supplyHubId": shipment.supply_hub_id,
        "supplyHubName": shipment.supply_hub.name if shipment.supply_hub_id else None,
        "localSupplierName": shipment.local_supplier_name,
        "storeId": shipment.store_id,
        "storeName": shipment.store.name,
        "status": shipment.status,
        "scheduledDate": shipment.scheduled_date,
        "deliveredAt": shipment.delivered_at,
        "createdAt": shipment.created_at,
        "items": [
            {
                "ingredientId": i.ingredient_id,
                "name": i.ingredient.name,
                "unit": i.ingredient.unit,
                "quantity": i.quantity,
            }
            for i in items
        ],
    }
    if distance_miles is not None:
        data["distanceMiles"] = Decimal(str(round(distance_miles, 1)))
    if short_items is not None:
        data["shortItems"] = short_items
    return data


def _hub_available(hub, ingredients, *, lock=True) -> dict:
    """{ingredient id: the hub's stock minus what its planned shipments will take} (LLD CreateShipment step 4).

    With `lock`, locks the hub's inventory rows so two shipments can't both count the same stock.
    """
    rows = Inventory.objects.filter(supply_hub=hub, ingredient__in=ingredients)
    on_hand = dict((rows.select_for_update() if lock else rows).values_list("ingredient_id", "quantity"))
    reserved = dict(
        ShipmentItem.objects.filter(
            shipment__supply_hub=hub, shipment__status=Shipment.PLANNED, ingredient__in=ingredients
        )
        .values("ingredient_id")
        .annotate(total=Sum("quantity"))
        .values_list("ingredient_id", "total")
    )
    zero = Decimal("0")
    return {i.id: on_hand.get(i.id, zero) - reserved.get(i.id, zero) for i in ingredients}


@transaction.atomic
def create_shipment(
    caller,
    *,
    store_id,
    scheduled_date,
    items,
    supply_hub_id=None,
    local_supplier_name=None,
    scheduled=False,
    preview=False,
):
    """LLD CreateShipment. `items` is [(ingredient_id, quantity)].

    `scheduled=True` is the supply hub node's nightly run for its SupplySchedules (no caller): a
    shipment the hub can't fully cover is still created, and the region's logistics managers are told
    (see forecasting.services.create_scheduled_shipments).
    `preview=True` runs every check and returns the shipment, distance, and the hub's available stock
    without saving anything, so the supply dashboard can show them before the logistics manager commits.
    """
    store = get_active_store(store_id)
    if scheduled:
        if caller is not None:
            raise NotPermitted("Only the supply hub creates scheduled shipments.")
    elif not (_is_super_admin(caller) or _is_logistics_for(caller, store.region_id)):
        raise NotPermitted("Only the logistics managers for this store's region can plan its shipments.")

    local_supplier_name = (local_supplier_name or "").strip() or None
    if bool(supply_hub_id) == bool(local_supplier_name):
        raise InvalidInput("Choose either a supply hub or a local supplier.", code="source_invalid")
    if local_supplier_name and len(local_supplier_name) > 100:
        raise InvalidInput("The supplier's name can be at most 100 characters.", code="source_invalid")

    hub = distance = None
    if supply_hub_id:
        hub = SupplyHub.objects.filter(id=as_uuid(supply_hub_id), is_active=True).first()
        if hub is None:
            raise NotFound("That supply hub was not found.", code="hub_not_found")
        distance = haversine_miles(hub.latitude, hub.longitude, store.latitude, store.longitude)
        if distance > MAX_HUB_DISTANCE_MILES:
            raise InvalidInput(
                f"{hub.name} is {distance:,.0f} miles from {store.name}. "
                f"A hub can only supply stores within {MAX_HUB_DISTANCE_MILES:,} miles.",
                code="hub_too_far",
            )

    scheduled_date = as_date(scheduled_date)
    if scheduled_date < store_today(store):
        raise InvalidInput("The delivery date can't be in the past.", code="date_in_past")

    lines = _parse_items(items)
    short = []
    if hub is not None:
        # TODO(Sprint 2, sync): for a hub in another region, ask the hub's node (or a store in its region).
        available = _hub_available(hub, [ingredient for ingredient, _ in lines])
        short = [
            {
                "ingredientId": ingredient.id,
                "name": ingredient.name,
                "requested": quantity,
                "available": max(available[ingredient.id], Decimal("0")),
            }
            for ingredient, quantity in lines
            if quantity > available[ingredient.id]
        ]
        if short and not scheduled:
            names = ", ".join(f"{s['name']} (has {s['available']})" for s in short)
            raise InvalidInput(
                f"{hub.name} doesn't have enough stock: {names}.",
                code="hub_stock_short",
                details={"shortItems": short},
            )

    if preview:
        return {
            "preview": True,
            "storeId": store.id,
            "storeName": store.name,
            "supplyHubId": hub.id if hub else None,
            "supplyHubName": hub.name if hub else None,
            "localSupplierName": local_supplier_name,
            "scheduledDate": scheduled_date,
            "distanceMiles": Decimal(str(round(distance, 1))) if hub else None,
            "items": [
                {
                    "ingredientId": ingredient.id,
                    "name": ingredient.name,
                    "unit": ingredient.unit,
                    "quantity": quantity,
                    "hubAvailable": available[ingredient.id] if hub else None,
                }
                for ingredient, quantity in lines
            ],
        }

    shipment = Shipment(
        store=store, supply_hub=hub, local_supplier_name=local_supplier_name, scheduled_date=scheduled_date
    )
    shipment.save()
    for ingredient, quantity in lines:
        ShipmentItem(shipment=shipment, ingredient=ingredient, quantity=quantity).save()

    if short:
        names = ", ".join(f"{s['name']} (needs {s['requested']}, has {s['available']})" for s in short)
        _notify(
            _logistics_managers_for(store.region_id),
            notifications.OTHER,
            f"{hub.name} is short for the scheduled shipment to {store.name} on {scheduled_date}: {names}.",
            store=store,
        )
    if not scheduled:
        events.audit(
            caller,
            "shipment created",
            shipment,
            details={
                "storeId": str(store.id),
                "supplyHubId": str(hub.id) if hub else None,
                "localSupplierName": local_supplier_name,
                "scheduledDate": scheduled_date.isoformat(),
                "items": [{"ingredientId": str(i.id), "quantity": str(q)} for i, q in lines],
            },
        )
    return shipment_to_dict(shipment, distance_miles=distance, short_items=short if scheduled else None)


def _shipment_regions(shipment) -> set:
    regions = {shipment.store.region_id}
    if shipment.supply_hub_id:
        regions.add(shipment.supply_hub.region_id)
    return regions


def _shipment_visible_to(caller, shipment) -> bool:
    """LLD UpdateShipmentStatus step 1: the caller's scoped Shipment table."""
    if caller is None:
        return False
    if caller.role == roles.SUPER_ADMIN:
        return True
    if caller.role == roles.LOGISTICS_MANAGER:
        return caller.region_id in _shipment_regions(shipment)
    return caller.role in (roles.MANAGER, roles.ADMIN) and is_staff_for_store(caller, shipment.store_id)


@transaction.atomic
def update_shipment_status(caller, shipment_id, status):
    """LLD UpdateShipmentStatus: planned -> in_transit or canceled, in_transit -> delivered.

    `in_transit` from a supply hub takes the stock out of the hub (`shipment_out`), and
    `delivered` adds it to the store (`shipment_in`). If any stock change fails, nothing changes.
    """
    if status not in (Shipment.IN_TRANSIT, Shipment.DELIVERED, Shipment.CANCELED):
        raise InvalidInput("Status must be in_transit, delivered, or canceled.", code="status_invalid")
    shipment = (
        Shipment.objects.select_for_update(of=("self",))
        .select_related("store", "supply_hub")
        .filter(id=as_uuid(shipment_id))
        .first()
    )
    if shipment is None or not _shipment_visible_to(caller, shipment):
        raise NotFound("That shipment was not found.", code="shipment_not_found")

    if status == Shipment.DELIVERED:
        if not _is_store_staff(caller, shipment.store):
            raise NotPermitted("Only the receiving store's managers and admins can confirm a delivery.")
    elif not (_is_super_admin(caller) or _is_logistics_for(caller, *_shipment_regions(shipment))):
        raise NotPermitted("Only the logistics managers for this shipment can send or cancel it.")

    old_status = shipment.status
    if status not in SHIPMENT_TRANSITIONS.get(old_status, set()):
        raise Conflict(
            f"A shipment that is {old_status.replace('_', ' ')} can't be marked {status.replace('_', ' ')}.",
            code="status_change_not_allowed",
        )
    items = list(shipment.items.all())
    if not items and status != Shipment.CANCELED:
        raise InvalidInput("This shipment has no items.", code="no_items")

    shipment.status = status
    if status == Shipment.DELIVERED:
        shipment.delivered_at = timezone.now()
    shipment.save(update_fields=["status", "delivered_at"])

    # TODO(Sprint 2, sync): run on a node that holds the stock: the hub's node (or a store in its
    # region) for in_transit, the receiving store's node (or its backup peer) for delivered.
    if status == Shipment.IN_TRANSIT and shipment.supply_hub_id:
        for item in items:
            apply_inventory_change(
                caller,
                ingredient_id=item.ingredient_id,
                change_amount=-item.quantity,
                reason=InventoryUsage.SHIPMENT_OUT,
                shipment_id=shipment.id,
            )
    elif status == Shipment.DELIVERED:
        for item in items:
            apply_inventory_change(
                caller,
                ingredient_id=item.ingredient_id,
                change_amount=item.quantity,
                reason=InventoryUsage.SHIPMENT_IN,
                shipment_id=shipment.id,
            )

    if status == Shipment.IN_TRANSIT:
        source = shipment.supply_hub.name if shipment.supply_hub_id else shipment.local_supplier_name
        _notify(
            _store_managers_and_admins(shipment.store),
            notifications.OTHER,
            f"A shipment from {source} is on its way to {shipment.store.name}. Confirm it when it arrives.",
            store=shipment.store,
        )
    events.audit(caller, "shipment status changed", shipment, details={"from": old_status, "to": status})
    return shipment_to_dict(shipment)


# --- RequestSupplies ---------------------------------------------------------------------------
@transaction.atomic
def request_supplies(caller, *, store_id, items, needed_by=None, notes=None):
    """LLD RequestSupplies. `items` is [(ingredient_id, quantity)]. Nothing is reserved or moved:
    the logistics manager fulfills the request with create_shipment()."""
    store = get_active_store(store_id)
    if caller is None or caller.role != roles.MANAGER or not is_staff_for_store(caller, store.id):
        raise NotPermitted("Only the store's managers can request supplies.")
    lines = _parse_items(items, max_items=MAX_SUPPLY_REQUEST_ITEMS)
    if needed_by is not None:
        needed_by = as_date(needed_by)
        if needed_by < store_today(store):
            raise InvalidInput("The needed-by date can't be in the past.", code="date_in_past")
    notes = (notes or "").strip() or None
    if notes and len(notes) > MAX_SUPPLY_REQUEST_NOTES:
        raise InvalidInput(f"Notes can be at most {MAX_SUPPLY_REQUEST_NOTES} characters.", code="notes_too_long")

    # TODO(Sprint 2, Dev A): use the auditLog entry's id as the request id once events.audit() returns it.
    request_id = uuid.uuid4()
    item_list = [
        {"ingredientId": ingredient.id, "name": ingredient.name, "unit": ingredient.unit, "quantity": quantity}
        for ingredient, quantity in lines
    ]
    events.audit(
        caller,
        "supply request created",
        store,
        details={
            "requestId": str(request_id),
            "items": [{"ingredientId": str(i["ingredientId"]), "quantity": str(i["quantity"])} for i in item_list],
            "neededBy": needed_by.isoformat() if needed_by else None,
            "notes": notes,
        },
    )

    logistics = _logistics_managers_for(store.region_id)
    recipients = logistics or _super_admins()
    summary = ", ".join(f"{i['name']} {i['quantity']} {i['unit']}" for i in item_list)
    message = f"Supply request {str(request_id)[:8]} from {store.name}: {summary}."
    if needed_by:
        message += f" Needed by {needed_by.isoformat()}."
    if notes:
        message += f" Notes: {notes}"
    _notify(recipients, notifications.OTHER, message, store=store)
    return {
        "requestId": request_id,
        "storeId": store.id,
        "items": item_list,
        "neededBy": needed_by,
        "notes": notes,
        "logisticsManagersNotified": len(logistics),
        "superAdminsNotified": 0 if logistics else len(recipients),
    }


# --- CheckForecastedShortages ------------------------------------------------------------------
def check_forecasted_shortages(caller, store_id, days_ahead=2):
    """LLD CheckForecastedShortages. Run once a day for each store (tasks.check_forecasted_shortages,
    no caller); a manager or admin for the store, or a super_admin, can also run it from the dashboard."""
    store = get_active_store(store_id)
    if caller is not None and not _is_store_staff(caller, store):
        raise NotPermitted("Only the store's managers and admins can check for shortages.")
    try:
        days_ahead = int(days_ahead)
    except (TypeError, ValueError) as exc:
        raise InvalidInput("Look ahead a whole number of days.", code="days_ahead_invalid") from exc
    if not 1 <= days_ahead <= 30:
        raise InvalidInput("Look ahead 1 to 30 days.", code="days_ahead_invalid")
    from forecasting.services import has_forecast, predicted_run_out_dates  # forecasting imports this module

    recipients = _store_managers_and_admins(store)
    if not has_forecast(store):
        _notify(
            recipients,
            notifications.LOW_STOCK,
            f"Stock forecasts are missing for {store.name}, so shortages can't be predicted. "
            "Ask your logistics manager to import usage history.",
            store=store,
        )
        raise NotFound(f"{store.name} has no stock forecast yet.", code="no_forecast")

    stock = {inv.ingredient_id: inv for inv in Inventory.objects.filter(store=store).select_related("ingredient")}
    run_out = predicted_run_out_dates(store, {i: inv.quantity for i, inv in stock.items()})
    limit = store_today(store) + timedelta(days=days_ahead)  # "less than `days_ahead` days of stock left"
    at_risk = {i: day for i, day in run_out.items() if day is not None and day < limit}
    arriving = ShipmentItem.objects.filter(
        shipment__store=store,
        shipment__status__in=[Shipment.PLANNED, Shipment.IN_TRANSIT],
        ingredient_id__in=list(at_risk),
    ).values_list("ingredient_id", "shipment__scheduled_date")
    for ingredient_id, arrives in arriving:
        if ingredient_id in at_risk and arrives < at_risk[ingredient_id]:
            del at_risk[ingredient_id]  # a shipment gets there first

    shortages = sorted(
        (
            {
                "ingredientId": i,
                "name": stock[i].ingredient.name,
                "unit": stock[i].ingredient.unit,
                "quantity": stock[i].quantity,
                "predictedRunOutDate": day,
            }
            for i, day in at_risk.items()
        ),
        key=lambda s: (s["predictedRunOutDate"], s["name"]),
    )
    since = timezone.now() - timedelta(hours=24)
    already = notifications.already_reported_ingredients(store, list(at_risk), since=since)
    new = [s for s in shortages if s["ingredientId"] not in already]
    if new:
        listing = "; ".join(f"{s['name']} (about {s['predictedRunOutDate']:%b %d})" for s in new)
        _notify(
            recipients,
            notifications.LOW_STOCK,
            f"Expected to run out at {store.name} soon: {listing}.",
            store=store,
            ingredients=[stock[s["ingredientId"]].ingredient for s in new],
        )
    return {"storeId": store.id, "daysAhead": days_ahead, "shortages": shortages, "reported": len(new)}


def check_all_forecasted_shortages() -> int:
    """The daily run of CheckForecastedShortages for each store. Returns how many stores were checked."""
    checked = 0
    # TODO(Sprint 2, sync): each store node checks only its own stores.
    for store_id in Store.objects.filter(is_active=True).values_list("id", flat=True):
        try:
            check_forecasted_shortages(None, store_id)
            checked += 1
        except ServiceError as exc:  # e.g. no forecast yet: the managers were told; go on to the next store
            logger.info("Shortage check for store %s: %s", store_id, exc.message)
    return checked


# --- Reads for the manager and supply dashboards (not LLD functions; see each docstring) --------
def _hubs_in_reach(stores) -> list:
    """[(hub, miles to the nearest of `stores`)] for active hubs within 1,000 miles of one of them (UC-30)."""
    hubs = []
    for hub in SupplyHub.objects.filter(is_active=True).order_by("name"):
        nearest = min(
            (haversine_miles(hub.latitude, hub.longitude, s.latitude, s.longitude) for s in stores), default=None
        )
        if nearest is not None and nearest <= MAX_HUB_DISTANCE_MILES:
            hubs.append((hub, nearest))
    return hubs


def get_supply_locations(caller) -> dict:
    """The stores and supply hubs the caller works with: a manager's or admin's stores; a logistics
    manager's region, its stores, and the hubs within 1,000 miles of them; every store and hub for a
    super_admin. The supply dashboard's location picker and the Inventory panel use it, so the server
    decides scope (LLD Supply Dashboard: "show only authorized locations")."""
    if caller is None or caller.role not in roles.ANALYTICS_ROLES:
        raise NotPermitted("Only staff can see supply locations.")
    stores = Store.objects.filter(is_active=True).select_related("region").order_by("name")
    region = None
    if caller.role == roles.LOGISTICS_MANAGER:
        stores = stores.filter(region_id=caller.region_id)
        region = caller.region
    elif caller.role != roles.SUPER_ADMIN:
        stores = stores.filter(id__in=stores_for(caller))
    stores = list(stores)
    hubs = []
    if caller.role == roles.SUPER_ADMIN:
        hubs = [(hub, None) for hub in SupplyHub.objects.filter(is_active=True).order_by("name")]
    elif caller.role == roles.LOGISTICS_MANAGER:
        hubs = _hubs_in_reach(stores)
    hub_list = [
        {
            "id": hub.id,
            "name": hub.name,
            "regionId": hub.region_id,
            "inYourRegion": region is not None and hub.region_id == region.id,
            "nearestStoreMiles": Decimal(str(round(miles, 1))) if miles is not None else None,
        }
        for hub, miles in hubs
    ]
    hub_list.sort(key=lambda h: (not h["inYourRegion"], h["name"]))
    return {
        "role": caller.role,
        "region": {"id": region.id, "name": region.name} if region else None,
        "stores": [{"id": s.id, "name": s.name, "regionId": s.region_id, "regionName": s.region.name} for s in stores],
        "hubs": hub_list,
    }


def get_hub_inventory(caller, supply_hub_id) -> dict:
    """A supply hub's stock, and what is left after its planned shipments ("available"). The supply
    dashboard shows hub inventories and the hub's available stock for manual routing (LLD Supply
    Dashboard). Logistics managers whose stores the hub can reach, and super_admins."""
    hub = SupplyHub.objects.filter(id=as_uuid(supply_hub_id), is_active=True).select_related("region").first()
    if hub is None:
        raise NotFound("That supply hub was not found.", code="hub_not_found")
    if not _is_super_admin(caller):
        if caller is None or caller.role != roles.LOGISTICS_MANAGER:
            raise NotPermitted("Only logistics managers can see supply hub stock.")
        region_stores = list(Store.objects.filter(region_id=caller.region_id, is_active=True))
        if hub.region_id != caller.region_id and hub not in [h for h, _ in _hubs_in_reach(region_stores)]:
            raise NotPermitted("That hub is too far from your region's stores to supply them.")
    rows = list(Inventory.objects.filter(supply_hub=hub).select_related("ingredient").order_by("ingredient__name"))
    available = _hub_available(hub, [r.ingredient for r in rows], lock=False)
    return {
        "supplyHubId": hub.id,
        "name": hub.name,
        "regionId": hub.region_id,
        "regionName": hub.region.name,
        "items": [
            {
                **inventory_to_dict(r),
                "name": r.ingredient.name,
                "unit": r.ingredient.unit,
                "category": r.ingredient.category,
                "available": available[r.ingredient_id],
            }
            for r in rows
        ],
    }


def get_shipments(caller, *, store_id=None, supply_hub_id=None, statuses=None) -> list:
    """The shipments the caller can see (the scoped Shipment table of LLD UpdateShipmentStatus step 1),
    latest delivery date first, at most 200. The manager dashboard lists in-transit shipments to
    confirm, and the supply dashboard lists them all (LLD Manager Dashboard, Supply Dashboard)."""
    if caller is None or caller.role not in roles.ANALYTICS_ROLES:
        raise NotPermitted("Only staff can see shipments.")
    found = Shipment.objects.select_related("store", "supply_hub").prefetch_related("items__ingredient")
    if caller.role == roles.LOGISTICS_MANAGER:
        found = found.filter(Q(store__region_id=caller.region_id) | Q(supply_hub__region_id=caller.region_id))
    elif caller.role != roles.SUPER_ADMIN:
        found = found.filter(store_id__in=stores_for(caller))
    if store_id:
        found = found.filter(store_id=as_uuid(store_id))
    if supply_hub_id:
        found = found.filter(supply_hub_id=as_uuid(supply_hub_id))
    if statuses:
        valid = {s for s, _ in Shipment.STATUS_CHOICES}
        if not set(statuses) <= valid:
            raise InvalidInput("Status must be planned, in_transit, delivered, or canceled.", code="status_invalid")
        found = found.filter(status__in=statuses)
    return [shipment_to_dict(s) for s in found.order_by("-scheduled_date", "-created_at")[:200]]
