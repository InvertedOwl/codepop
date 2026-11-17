from django.contrib import admin

from .models import SupplyForecast, SupplySchedule, SupplyUsageRecord


@admin.register(SupplyUsageRecord)
class SupplyUsageRecordAdmin(admin.ModelAdmin):
    list_display = ("store", "ingredient", "date", "quantity_used", "csv_import")
    list_filter = ("store",)
    search_fields = ("ingredient__name",)
    date_hierarchy = "date"


@admin.register(SupplyForecast)
class SupplyForecastAdmin(admin.ModelAdmin):
    list_display = ("store", "ingredient", "date", "predicted_quantity", "lower_bound", "upper_bound", "created_at")
    list_filter = ("store", "model_type")
    search_fields = ("ingredient__name",)
    date_hierarchy = "date"


@admin.register(SupplySchedule)
class SupplyScheduleAdmin(admin.ModelAdmin):
    list_display = ("store", "ingredient", "supply_hub", "quantity", "frequency", "start_date")
    list_filter = ("store", "supply_hub", "frequency")
    search_fields = ("ingredient__name",)
