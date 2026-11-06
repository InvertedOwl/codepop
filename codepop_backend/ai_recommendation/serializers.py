from rest_framework import serializers

from catalog.models import Drink


class GenerateDrinkSerializer(serializers.Serializer):
    storeId = serializers.UUIDField()
    size = serializers.ChoiceField(choices=Drink.SIZES, default="medium")
    iceLevel = serializers.ChoiceField(choices=Drink.ICE_LEVELS, default="medium")
