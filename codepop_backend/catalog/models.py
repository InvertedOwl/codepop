"""Soda Catalog Module tables (LLD > Drinks and Preferences, Inventory and Supply)."""

from django.db import models
from django.db.models import Q
from django.utils import timezone

from common.models import SyncedModel
from common.money import MoneyField

QTY = {"max_digits": 10, "decimal_places": 2}  # ingredient quantities, in the ingredient's unit


class Ingredient(SyncedModel):
    SODA, SYRUP, CREAM, ADD_IN = "soda", "syrup", "cream", "add_in"
    CATEGORY_CHOICES = [(SODA, "Soda"), (SYRUP, "Syrup"), (CREAM, "Cream"), (ADD_IN, "Add-in")]

    name = models.CharField(max_length=100, unique=True)
    category = models.CharField(max_length=10, choices=CATEGORY_CHOICES)
    unit = models.CharField(max_length=32)  # e.g. "oz", "pump", "piece"
    threshold_level = models.DecimalField(**QTY)  # default low-stock level copied to inventory
    allergens = models.TextField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "ingredient"
        ordering = ["category", "name"]
        constraints = [
            models.CheckConstraint(
                condition=Q(category__in=["soda", "syrup", "cream", "add_in"]), name="ingredient_category_valid"
            ),
            models.CheckConstraint(condition=Q(threshold_level__gte=0), name="ingredient_threshold_nonnegative"),
        ]

    def __str__(self):
        return self.name


class IngredientFlavorTag(SyncedModel):
    """An ingredient's flavor profile, one row per tag (replaces the CSV type/best-match columns)."""

    FLAVOR, PAIRS_WITH_SYRUP, PAIRS_WITH_SODA = "flavor", "pairs_with_syrup", "pairs_with_soda"
    TAG_TYPE_CHOICES = [(FLAVOR, FLAVOR), (PAIRS_WITH_SYRUP, PAIRS_WITH_SYRUP), (PAIRS_WITH_SODA, PAIRS_WITH_SODA)]

    ingredient = models.ForeignKey(Ingredient, on_delete=models.CASCADE, related_name="flavor_tags")
    tag_type = models.CharField(max_length=16, choices=TAG_TYPE_CHOICES)
    tag = models.CharField(max_length=32)  # lowercase

    deterministic_id_fields = ("ingredient_id", "tag_type", "tag")

    class Meta:
        db_table = "ingredientFlavorTag"
        constraints = [
            models.UniqueConstraint(fields=["ingredient", "tag_type", "tag"], name="flavor_tag_unique"),
            models.CheckConstraint(
                condition=Q(tag_type__in=["flavor", "pairs_with_syrup", "pairs_with_soda"]),
                name="flavor_tag_type_valid",
            ),
        ]


class Drink(SyncedModel):
    """A recipe. Never edited after creation: editing makes a new row and deactivates the old one."""

    MENU, MANUAL, AI_GENERATED = "menu", "manual", "ai_generated"
    SOURCE_CHOICES = [(MENU, "Menu"), (MANUAL, "Manual"), (AI_GENERATED, "AI generated")]
    SIZES = ["small", "medium", "large"]
    ICE_LEVELS = ["none", "light", "medium", "heavy"]

    name = models.CharField(max_length=100)
    source = models.CharField(max_length=12, choices=SOURCE_CHOICES)
    created_by = models.ForeignKey("users.User", on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    size = models.CharField(max_length=6, choices=[(s, s) for s in SIZES])
    ice_level = models.CharField(max_length=6, choices=[(s, s) for s in ICE_LEVELS])
    base_price = MoneyField()
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "drink"
        constraints = [
            models.CheckConstraint(
                condition=~Q(source="menu") | Q(created_by__isnull=True), name="drink_menu_has_no_creator"
            ),
            models.CheckConstraint(
                condition=Q(source__in=["menu", "manual", "ai_generated"]), name="drink_source_valid"
            ),
            models.CheckConstraint(condition=Q(size__in=["small", "medium", "large"]), name="drink_size_valid"),
            models.CheckConstraint(
                condition=Q(ice_level__in=["none", "light", "medium", "heavy"]), name="drink_ice_valid"
            ),
            models.CheckConstraint(condition=Q(base_price__gte=0), name="drink_price_nonnegative"),
        ]

    def __str__(self):
        return self.name


class DrinkIngredient(SyncedModel):
    drink = models.ForeignKey(Drink, on_delete=models.CASCADE, related_name="ingredients")
    ingredient = models.ForeignKey(Ingredient, on_delete=models.PROTECT, related_name="+")
    amount = models.DecimalField(**QTY)

    class Meta:
        db_table = "drinkIngredient"
        constraints = [
            models.UniqueConstraint(fields=["drink", "ingredient"], name="drink_ingredient_unique"),
            models.CheckConstraint(condition=Q(amount__gt=0), name="drink_ingredient_amount_positive"),
        ]


class Inventory(SyncedModel):
    """Stock of one ingredient at one store or supply hub.

    `quantity` and `last_updated` are a local cache of the InventoryUsage rows
    (recomputed on each node, never synced). Always change stock by adding an
    InventoryUsage row through catalog.services.record_inventory_change().
    """

    ingredient = models.ForeignKey(Ingredient, on_delete=models.PROTECT, related_name="inventory")
    store = models.ForeignKey("users.Store", on_delete=models.PROTECT, null=True, blank=True, related_name="inventory")
    supply_hub = models.ForeignKey(
        "users.SupplyHub", on_delete=models.PROTECT, null=True, blank=True, related_name="inventory"
    )
    quantity = models.DecimalField(default=0, **QTY)  # may briefly go negative (see LLD)
    threshold_level = models.DecimalField(**QTY)
    last_updated = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "inventory"
        verbose_name_plural = "inventory"
        constraints = [
            models.CheckConstraint(
                condition=(Q(store__isnull=False) & Q(supply_hub__isnull=True))
                | (Q(store__isnull=True) & Q(supply_hub__isnull=False)),
                name="inventory_store_xor_hub",
            ),
            models.UniqueConstraint(
                fields=["store", "ingredient"],
                condition=Q(store__isnull=False),
                name="inventory_store_ingredient_unique",
            ),
            models.UniqueConstraint(
                fields=["supply_hub", "ingredient"],
                condition=Q(supply_hub__isnull=False),
                name="inventory_hub_ingredient_unique",
            ),
            models.CheckConstraint(condition=Q(threshold_level__gte=0), name="inventory_threshold_nonnegative"),
        ]

    @property
    def in_stock(self) -> bool:
        return self.quantity > 0

    @property
    def is_low(self) -> bool:
        return self.quantity <= self.threshold_level


class InventoryUsage(SyncedModel):
    ORDER, SHIPMENT_IN, SHIPMENT_OUT, RESTOCK, WASTE, CORRECTION = (
        "order",
        "shipment_in",
        "shipment_out",
        "restock",
        "waste",
        "correction",
    )
    REASON_CHOICES = [(r, r) for r in (ORDER, SHIPMENT_IN, SHIPMENT_OUT, RESTOCK, WASTE, CORRECTION)]

    inventory = models.ForeignKey(Inventory, on_delete=models.PROTECT, related_name="usage")
    order = models.ForeignKey("orders.Order", on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    shipment = models.ForeignKey("Shipment", on_delete=models.PROTECT, null=True, blank=True, related_name="usage")
    change_amount = models.DecimalField(**QTY)
    reason = models.CharField(max_length=12, choices=REASON_CHOICES)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "inventoryUsage"
        indexes = [models.Index(fields=["inventory", "created_at"], name="inv_usage_inventory_created")]
        constraints = [
            models.CheckConstraint(condition=~Q(change_amount=0), name="inv_usage_change_nonzero"),
            models.CheckConstraint(
                condition=(Q(reason="order") & Q(order__isnull=False)) | (~Q(reason="order") & Q(order__isnull=True)),
                name="inv_usage_order_iff_reason_order",
            ),
            models.CheckConstraint(
                condition=(Q(reason__in=["shipment_in", "shipment_out"]) & Q(shipment__isnull=False))
                | (~Q(reason__in=["shipment_in", "shipment_out"]) & Q(shipment__isnull=True)),
                name="inv_usage_shipment_iff_reason_shipment",
            ),
            models.CheckConstraint(
                condition=~Q(reason__in=["order", "shipment_out", "waste"]) | Q(change_amount__lt=0),
                name="inv_usage_outflow_negative",
            ),
            models.CheckConstraint(
                condition=~Q(reason__in=["shipment_in", "restock"]) | Q(change_amount__gt=0),
                name="inv_usage_inflow_positive",
            ),
            models.CheckConstraint(
                condition=Q(reason__in=["order", "shipment_in", "shipment_out", "restock", "waste", "correction"]),
                name="inv_usage_reason_valid",
            ),
        ]


class Shipment(SyncedModel):
    """Supplies moving from a supply hub (or a local supplier) to a store.

    No stock moves while a shipment is `planned`. `in_transit` takes the stock out of the hub
    (`shipment_out`) and `delivered` adds it to the store (`shipment_in`); see
    catalog.services.update_shipment_status().
    """

    PLANNED, IN_TRANSIT, DELIVERED, CANCELED = "planned", "in_transit", "delivered", "canceled"
    STATUS_CHOICES = [
        (PLANNED, "Planned"),
        (IN_TRANSIT, "In transit"),
        (DELIVERED, "Delivered"),
        (CANCELED, "Canceled"),
    ]

    supply_hub = models.ForeignKey(
        "users.SupplyHub", on_delete=models.PROTECT, null=True, blank=True, related_name="shipments"
    )
    local_supplier_name = models.CharField(max_length=100, null=True, blank=True)
    store = models.ForeignKey("users.Store", on_delete=models.PROTECT, related_name="shipments")
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=PLANNED)
    scheduled_date = models.DateField()  # the store's local date
    delivered_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "shipment"
        constraints = [
            models.CheckConstraint(
                condition=Q(status__in=["planned", "in_transit", "delivered", "canceled"]),
                name="shipment_status_valid",
            ),
            models.CheckConstraint(
                condition=(Q(status="delivered") & Q(delivered_at__isnull=False))
                | (~Q(status="delivered") & Q(delivered_at__isnull=True)),
                name="shipment_delivered_at_iff_delivered",
            ),
            models.CheckConstraint(
                condition=(Q(supply_hub__isnull=False) & Q(local_supplier_name__isnull=True))
                | (Q(supply_hub__isnull=True) & Q(local_supplier_name__isnull=False)),
                name="shipment_hub_xor_local_supplier",
            ),
        ]

    def __str__(self):
        source = self.supply_hub.name if self.supply_hub_id else self.local_supplier_name
        return f"{source} to {self.store.name} on {self.scheduled_date} ({self.status})"


class ShipmentItem(SyncedModel):
    shipment = models.ForeignKey(Shipment, on_delete=models.CASCADE, related_name="items")
    ingredient = models.ForeignKey(Ingredient, on_delete=models.PROTECT, related_name="+")
    quantity = models.DecimalField(**QTY)

    class Meta:
        db_table = "shipmentItem"
        constraints = [
            models.UniqueConstraint(fields=["shipment", "ingredient"], name="shipment_item_unique"),
            models.CheckConstraint(condition=Q(quantity__gt=0), name="shipment_item_quantity_positive"),
        ]
