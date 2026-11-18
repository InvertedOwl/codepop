"""Supply Forecasting Module tables (LLD > Inventory and Supply).

Regional data: held by the region's supply hub node and the stores in its region.
"""

from django.db import models
from django.db.models import Q
from django.utils import timezone

from common.models import SyncedModel

QTY = {"max_digits": 10, "decimal_places": 2}  # ingredient quantities, in the ingredient's unit


class SupplyUsageRecord(SyncedModel):
    """One store's usage of one supply item on one day, imported by ImportSupplyUsageCSV().

    A later import with the same (store, ingredient, date) updates `quantity_used` and `csv_import`,
    so the newest import's value is used. `date` is the store's local date.
    """

    csv_import = models.ForeignKey("common.CsvImport", on_delete=models.PROTECT, related_name="+")
    store = models.ForeignKey("users.Store", on_delete=models.PROTECT, related_name="+")
    ingredient = models.ForeignKey("catalog.Ingredient", on_delete=models.PROTECT, related_name="+")
    date = models.DateField()
    quantity_used = models.DecimalField(**QTY)

    deterministic_id_fields = ("store_id", "ingredient_id", "date")

    class Meta:
        db_table = "supplyUsageRecord"
        constraints = [
            models.UniqueConstraint(fields=["store", "ingredient", "date"], name="supply_usage_one_row_per_day"),
            models.CheckConstraint(condition=Q(quantity_used__gte=0), name="supply_usage_quantity_nonnegative"),
        ]

    def __str__(self):
        return f"{self.store_id} {self.ingredient_id} {self.date}: {self.quantity_used}"


class SupplyForecast(SyncedModel):
    """One forecast run's prediction for one store, supply item, and day.

    Each run adds rows (all sharing one `created_at`) instead of overwriting; readers use the most
    recent run for each store and ingredient (latest_forecasts() in services.py).
    """

    PROPHET, SARIMA, BASELINE = "prophet", "sarima", "baseline"
    # `baseline` is the Sprint 2 weekly-average model; Prophet and SARIMA replace it in Sprint 3.
    MODEL_CHOICES = [(PROPHET, "Prophet"), (SARIMA, "SARIMA"), (BASELINE, "Baseline (weekly average)")]

    store = models.ForeignKey("users.Store", on_delete=models.PROTECT, related_name="+")
    ingredient = models.ForeignKey("catalog.Ingredient", on_delete=models.PROTECT, related_name="+")
    csv_import = models.ForeignKey(
        "common.CsvImport", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    date = models.DateField()  # the store's local date
    predicted_quantity = models.DecimalField(**QTY)
    lower_bound = models.DecimalField(**QTY)
    upper_bound = models.DecimalField(**QTY)
    model_type = models.CharField(max_length=8, choices=MODEL_CHOICES)
    created_at = models.DateTimeField(default=timezone.now)  # the same for every row of one run

    class Meta:
        db_table = "supplyForecast"
        constraints = [
            models.UniqueConstraint(
                fields=["store", "ingredient", "date", "created_at"], name="supply_forecast_one_row_per_run_day"
            ),
            models.CheckConstraint(
                condition=Q(predicted_quantity__gte=0), name="supply_forecast_prediction_nonnegative"
            ),
            models.CheckConstraint(
                condition=Q(lower_bound__lte=models.F("predicted_quantity"))
                & Q(predicted_quantity__lte=models.F("upper_bound")),
                name="supply_forecast_bounds_ordered",
            ),
            models.CheckConstraint(
                condition=Q(model_type__in=["prophet", "sarima", "baseline"]), name="supply_forecast_model_valid"
            ),
        ]


class SupplySchedule(SyncedModel):
    """A recurring delivery of one supply item from a hub to a store.

    At most one per store and ingredient (deterministic id). A schedule that ends is deleted with
    common.sync.delete_synced(); shipments already created from it are not changed.
    """

    DAILY, WEEKLY, BIWEEKLY, MONTHLY = "daily", "weekly", "biweekly", "monthly"
    FREQUENCY_CHOICES = [(DAILY, "Daily"), (WEEKLY, "Weekly"), (BIWEEKLY, "Every two weeks"), (MONTHLY, "Monthly")]

    supply_hub = models.ForeignKey("users.SupplyHub", on_delete=models.PROTECT, related_name="+")
    store = models.ForeignKey("users.Store", on_delete=models.PROTECT, related_name="+")
    ingredient = models.ForeignKey("catalog.Ingredient", on_delete=models.PROTECT, related_name="+")
    quantity = models.DecimalField(**QTY)
    frequency = models.CharField(max_length=8, choices=FREQUENCY_CHOICES)
    start_date = models.DateField()  # the first delivery, in the store's local date
    created_by = models.ForeignKey("users.User", on_delete=models.PROTECT, null=True, blank=True, related_name="+")

    deterministic_id_fields = ("store_id", "ingredient_id")

    class Meta:
        db_table = "supplySchedule"
        constraints = [
            models.UniqueConstraint(fields=["store", "ingredient"], name="supply_schedule_one_per_store_item"),
            models.CheckConstraint(condition=Q(quantity__gt=0), name="supply_schedule_quantity_positive"),
            models.CheckConstraint(
                condition=Q(frequency__in=["daily", "weekly", "biweekly", "monthly"]),
                name="supply_schedule_frequency_valid",
            ),
        ]
