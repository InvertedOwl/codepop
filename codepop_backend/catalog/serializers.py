from rest_framework import serializers

from .models import Drink, Ingredient


class DrinkIngredientInSerializer(serializers.Serializer):
    ingredientId = serializers.UUIDField()
    amount = serializers.DecimalField(max_digits=10, decimal_places=2)


class CreateDrinkSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=100, required=False, allow_blank=True)
    size = serializers.ChoiceField(choices=Drink.SIZES)
    iceLevel = serializers.ChoiceField(choices=Drink.ICE_LEVELS)
    source = serializers.ChoiceField(choices=[Drink.MANUAL, Drink.AI_GENERATED], default=Drink.MANUAL)
    ingredients = DrinkIngredientInSerializer(many=True)


class MenuQuerySerializer(serializers.Serializer):
    storeId = serializers.UUIDField(required=False)
    drinkIds = serializers.CharField(required=False, help_text="Comma-separated drink ids")

    def validate_drinkIds(self, value):  # noqa: N802 - DRF naming
        field = serializers.UUIDField()
        return [field.to_internal_value(v.strip()) for v in value.split(",") if v.strip()]


class IngredientQuerySerializer(serializers.Serializer):
    storeId = serializers.UUIDField(required=False)
    category = serializers.ChoiceField(choices=[c for c, _ in Ingredient.CATEGORY_CHOICES], required=False)


class InventoryQuerySerializer(serializers.Serializer):
    ingredientIds = serializers.CharField(required=False)
    drinkIds = serializers.CharField(required=False)

    def _ids(self, value):
        field = serializers.UUIDField()
        return [field.to_internal_value(v.strip()) for v in value.split(",") if v.strip()]

    def validate_ingredientIds(self, value):  # noqa: N802
        return self._ids(value)

    def validate_drinkIds(self, value):  # noqa: N802
        return self._ids(value)


class UpdateInventorySerializer(serializers.Serializer):
    ingredientId = serializers.UUIDField()
    changeAmount = serializers.DecimalField(max_digits=10, decimal_places=2)
    reason = serializers.CharField(max_length=12)


class SupplyItemInSerializer(serializers.Serializer):
    ingredientId = serializers.UUIDField()
    quantity = serializers.DecimalField(max_digits=10, decimal_places=2)


class CreateShipmentSerializer(serializers.Serializer):
    storeId = serializers.UUIDField()
    scheduledDate = serializers.DateField()
    items = SupplyItemInSerializer(many=True)
    supplyHubId = serializers.UUIDField(required=False, allow_null=True)
    localSupplierName = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    preview = serializers.BooleanField(required=False, default=False, help_text="Check only; save nothing")


class ShipmentStatusSerializer(serializers.Serializer):
    status = serializers.CharField(max_length=10)


class ShipmentQuerySerializer(serializers.Serializer):
    storeId = serializers.UUIDField(required=False)
    supplyHubId = serializers.UUIDField(required=False)
    status = serializers.CharField(required=False, help_text="Comma-separated statuses")

    def validate_status(self, value):
        return [v.strip() for v in value.split(",") if v.strip()]


class ShortageCheckSerializer(serializers.Serializer):
    daysAhead = serializers.IntegerField(required=False, default=2)


class RequestSuppliesSerializer(serializers.Serializer):
    items = SupplyItemInSerializer(many=True)
    neededBy = serializers.DateField(required=False, allow_null=True)
    notes = serializers.CharField(required=False, allow_blank=True, allow_null=True)
