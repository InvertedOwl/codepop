from django.contrib import admin

from .models import SupplyUsageRecord


@admin.register(SupplyUsageRecord)
class SupplyUsageRecordAdmin(admin.ModelAdmin):
    list_display = ("store", "ingredient", "date", "quantity_used", "csv_import")
    list_filter = ("store",)
    search_fields = ("ingredient__name",)
    date_hierarchy = "date"
