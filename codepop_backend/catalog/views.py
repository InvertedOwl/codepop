"""Soda Catalog API."""

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from common.api import caller_of, valid
from common.errors import NotFound

from . import serializers as s
from . import services


class MenuView(APIView):
    """GetMenu."""

    permission_classes = [AllowAny]

    @extend_schema(parameters=[s.MenuQuerySerializer], responses=OpenApiTypes.OBJECT)
    def get(self, request):
        q = valid(s.MenuQuerySerializer, request, request.query_params)
        return Response({"drinks": services.get_menu(q.get("storeId"), q.get("drinkIds"))})


class IngredientsView(APIView):
    """GetIngredients."""

    permission_classes = [AllowAny]

    @extend_schema(parameters=[s.IngredientQuerySerializer], responses=OpenApiTypes.OBJECT)
    def get(self, request):
        q = valid(s.IngredientQuerySerializer, request, request.query_params)
        return Response({"ingredients": services.get_ingredients(q.get("storeId"), q.get("category"))})


class DrinksView(APIView):
    """CreateCustomDrink."""

    permission_classes = [AllowAny]

    @extend_schema(request=s.CreateDrinkSerializer, responses={201: OpenApiTypes.OBJECT})
    def post(self, request):
        data = valid(s.CreateDrinkSerializer, request)
        drink = services.create_custom_drink(
            caller_of(request),
            name=data.get("name") or None,
            size=data["size"],
            ice_level=data["iceLevel"],
            source=data["source"],
            ingredients=[(i["ingredientId"], i["amount"]) for i in data["ingredients"]],
        )
        return Response(drink, status=status.HTTP_201_CREATED)


class DrinkDetailView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request, drink_id):
        drinks = services.load_drinks([drink_id], request.query_params.get("storeId"))
        if not drinks:
            raise NotFound("Drink not found.", code="drink_not_found")
        return Response(drinks[0])


class StoreInventoryView(APIView):
    """CheckInventory. Everyone sees in/out of stock; staff for the store also see quantities."""

    permission_classes = [AllowAny]

    @extend_schema(parameters=[s.InventoryQuerySerializer], responses=OpenApiTypes.OBJECT)
    def get(self, request, store_id):
        q = valid(s.InventoryQuerySerializer, request, request.query_params)
        return Response(
            services.check_inventory(caller_of(request), store_id, q.get("ingredientIds"), q.get("drinkIds"))
        )
