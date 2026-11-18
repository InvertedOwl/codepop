from django.contrib import admin

from .models import Drink, DrinkIngredient, Ingredient, IngredientFlavorTag, Inventory, Shipment, ShipmentItem


class FlavorTagInline(admin.TabularInline):
    model = IngredientFlavorTag
    fields = ("tag_type", "tag")
    extra = 0


@admin.register(Ingredient)
class IngredientAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "unit", "threshold_level", "is_active")
    list_filter = ("category", "is_active")
    search_fields = ("name",)
    inlines = [FlavorTagInline]


class DrinkIngredientInline(admin.TabularInline):
    model = DrinkIngredient
    fields = ("ingredient", "amount")
    extra = 0


@admin.register(Drink)
class DrinkAdmin(admin.ModelAdmin):
    list_display = ("name", "source", "size", "base_price", "is_active", "created_at")
    list_filter = ("source", "is_active")
    search_fields = ("name",)
    inlines = [DrinkIngredientInline]


@admin.register(Inventory)
class InventoryAdmin(admin.ModelAdmin):
    list_display = ("ingredient", "store", "supply_hub", "quantity", "threshold_level", "last_updated")
    list_filter = ("store", "supply_hub")
    search_fields = ("ingredient__name",)
    readonly_fields = ("quantity", "last_updated")  # change stock with record_inventory_change()


class ShipmentItemInline(admin.TabularInline):
    model = ShipmentItem
    fields = ("ingredient", "quantity")
    extra = 0


@admin.register(Shipment)
class ShipmentAdmin(admin.ModelAdmin):
    list_display = ("store", "supply_hub", "local_supplier_name", "status", "scheduled_date", "delivered_at")
    list_filter = ("status", "supply_hub")
    # Change status with catalog.services.update_shipment_status(), which moves the stock.
    readonly_fields = ("status", "delivered_at")
    inlines = [ShipmentItemInline]
