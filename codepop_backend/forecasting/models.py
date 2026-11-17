"""Supply Forecasting Module tables (LLD > Inventory and Supply).

Regional data: held by the region's supply hub node and the stores in its region.
"""

from django.db import models
from django.db.models import Q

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
