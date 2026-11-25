from rest_framework import serializers

from catalog.models import Drink


class GenerateDrinkSerializer(serializers.Serializer):
    storeId = serializers.UUIDField()
    size = serializers.ChoiceField(choices=Drink.SIZES, default="medium")
    iceLevel = serializers.ChoiceField(choices=Drink.ICE_LEVELS, default="medium")


class RecommendationsQuerySerializer(serializers.Serializer):
    storeId = serializers.UUIDField()
    limit = serializers.IntegerField(required=False, default=5)  # 1-20, checked by the service


class DrinkTrendsQuerySerializer(serializers.Serializer):
    storeId = serializers.UUIDField(required=False)  # required unless the caller is staff
    startDate = serializers.DateField(required=False)  # default: the last 30 days
    endDate = serializers.DateField(required=False)
    sortBy = serializers.CharField(required=False, default="orders")  # orders, rating, revenue (service)
    limit = serializers.IntegerField(required=False, default=10)  # 1-100, checked by the service


class PopularIngredientsQuerySerializer(serializers.Serializer):
    storeId = serializers.UUIDField(required=False)  # left out: every store the caller can see
    startDate = serializers.DateField()
    endDate = serializers.DateField()
    category = serializers.CharField(required=False)  # soda, syrup, cream, add_in; checked by the service
    limit = serializers.IntegerField(required=False, default=10)  # 1-100, checked by the service
