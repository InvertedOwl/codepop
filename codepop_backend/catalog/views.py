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
    """CheckInventory (GET) and UpdateInventory (POST). Everyone sees in/out of stock; staff for the
    store also see quantities. Only the store's managers and admins can change stock."""

    permission_classes = [AllowAny]

    @extend_schema(parameters=[s.InventoryQuerySerializer], responses=OpenApiTypes.OBJECT)
    def get(self, request, store_id):
        q = valid(s.InventoryQuerySerializer, request, request.query_params)
        return Response(
            services.check_inventory(caller_of(request), store_id, q.get("ingredientIds"), q.get("drinkIds"))
        )

    @extend_schema(request=s.UpdateInventorySerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request, store_id):
        data = valid(s.UpdateInventorySerializer, request)
        return Response(
            services.update_inventory(
                caller_of(request),
                store_id=store_id,
                ingredient_id=data["ingredientId"],
                change_amount=data["changeAmount"],
                reason=data["reason"],
            )
        )


class SupplyRequestsView(APIView):
    """RequestSupplies: a store's manager asks the region's logistics managers for supplies."""

    @extend_schema(request=s.RequestSuppliesSerializer, responses={201: OpenApiTypes.OBJECT})
    def post(self, request, store_id):
        data = valid(s.RequestSuppliesSerializer, request)
        result = services.request_supplies(
            caller_of(request),
            store_id=store_id,
            items=[(i["ingredientId"], i["quantity"]) for i in data["items"]],
            needed_by=data.get("neededBy"),
            notes=data.get("notes"),
        )
        return Response(result, status=status.HTTP_201_CREATED)


class ShipmentsView(APIView):
    """CreateShipment (POST; `preview: true` checks without saving) and the caller's shipments (GET)."""

    @extend_schema(parameters=[s.ShipmentQuerySerializer], responses=OpenApiTypes.OBJECT)
    def get(self, request):
        q = valid(s.ShipmentQuerySerializer, request, request.query_params)
        shipments = services.get_shipments(
            caller_of(request), store_id=q.get("storeId"), supply_hub_id=q.get("supplyHubId"), statuses=q.get("status")
        )
        return Response({"shipments": shipments})

    @extend_schema(request=s.CreateShipmentSerializer, responses={201: OpenApiTypes.OBJECT})
    def post(self, request):
        data = valid(s.CreateShipmentSerializer, request)
        shipment = services.create_shipment(
            caller_of(request),
            store_id=data["storeId"],
            scheduled_date=data["scheduledDate"],
            items=[(i["ingredientId"], i["quantity"]) for i in data["items"]],
            supply_hub_id=data.get("supplyHubId"),
            local_supplier_name=data.get("localSupplierName"),
            preview=data["preview"],
        )
        return Response(shipment, status=status.HTTP_200_OK if data["preview"] else status.HTTP_201_CREATED)


class ShipmentStatusView(APIView):
    """UpdateShipmentStatus."""

    @extend_schema(request=s.ShipmentStatusSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request, shipment_id):
        data = valid(s.ShipmentStatusSerializer, request)
        return Response(services.update_shipment_status(caller_of(request), shipment_id, data["status"]))


class ForecastedShortagesView(APIView):
    """CheckForecastedShortages, run from the manager dashboard (it also runs every morning)."""

    @extend_schema(request=s.ShortageCheckSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request, store_id):
        data = valid(s.ShortageCheckSerializer, request)
        return Response(services.check_forecasted_shortages(caller_of(request), store_id, data["daysAhead"]))


class SupplyLocationsView(APIView):
    """The stores and supply hubs the signed-in staff member works with."""

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request):
        return Response(services.get_supply_locations(caller_of(request)))


class HubInventoryView(APIView):
    """A supply hub's stock and what is available after its planned shipments."""

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request, hub_id):
        return Response(services.get_hub_inventory(caller_of(request), hub_id))
