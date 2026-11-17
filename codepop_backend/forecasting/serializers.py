from datetime import date
from decimal import Decimal

from rest_framework import serializers


class SupplyUsageRowSerializer(serializers.Serializer):
    """One line of a supply usage CSV (LLD ImportSupplyUsageCSV step 2).

    `context` holds the lookups built once per file, so checking a row never queries the database:
        stores       {lower-cased address: [Store, ...]} for active stores the caller may import for
        ingredients  {lower-cased name: Ingredient} for active ingredients
        today        {store id: the store's local date}
    """

    store_address = serializers.CharField()
    supply_item = serializers.CharField()
    date = serializers.DateField(input_formats=["%Y-%m-%d"])
    quantity_used = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal("0"))

    def validate_store_address(self, value):
        stores = self.context["stores"].get(" ".join(value.split()).lower(), [])
        if not stores:
            raise serializers.ValidationError("No active store in your region has this address.")
        if len(stores) > 1:
            raise serializers.ValidationError("More than one store has this address.")
        return stores[0]

    def validate_supply_item(self, value):
        ingredient = self.context["ingredients"].get(value.lower())
        if ingredient is None:
            raise serializers.ValidationError("No active supply item has this name.")
        return ingredient

    def validate_date(self, value):
        if value > max(self.context["today"].values(), default=date.max):
            raise serializers.ValidationError("The date can't be in the future.")
        return value

    def validate(self, attrs):
        if attrs["date"] > self.context["today"][attrs["store_address"].id]:
            raise serializers.ValidationError({"date": "The date can't be in the future at this store."})
        return attrs


class CsvTextSerializer(serializers.Serializer):
    """A CSV file sent as text in JSON (ImportSupplyUsageCSV from the app)."""

    fileName = serializers.CharField(max_length=255)
    content = serializers.CharField(allow_blank=True, trim_whitespace=False)


def _ids(value):
    field = serializers.UUIDField()
    return [field.to_internal_value(v.strip()) for v in value.split(",") if v.strip()]


class ForecastRunSerializer(serializers.Serializer):
    storeIds = serializers.ListField(child=serializers.UUIDField(), required=False)
    ingredientIds = serializers.ListField(child=serializers.UUIDField(), required=False)


class ForecastQuerySerializer(serializers.Serializer):
    storeId = serializers.UUIDField(required=False)
    ingredientIds = serializers.CharField(required=False, help_text="Comma-separated ingredient ids")
    startDate = serializers.DateField(required=False)
    endDate = serializers.DateField(required=False)
    groupBy = serializers.CharField(required=False, default="day")

    def validate_ingredientIds(self, value):  # noqa: N802 - DRF naming
        return _ids(value)


class ScheduleQuerySerializer(serializers.Serializer):
    storeId = serializers.UUIDField(required=False)
    supplyHubId = serializers.UUIDField(required=False)
    ingredientIds = serializers.CharField(required=False, help_text="Comma-separated ingredient ids")

    def validate_ingredientIds(self, value):  # noqa: N802
        return _ids(value)


class SaveScheduleSerializer(serializers.Serializer):
    storeId = serializers.UUIDField()
    ingredientId = serializers.UUIDField()
    supplyHubId = serializers.UUIDField()
    quantity = serializers.DecimalField(max_digits=10, decimal_places=2)
    frequency = serializers.CharField(max_length=8)
    startDate = serializers.DateField(required=False, allow_null=True)
