"""AI Recommendation API."""

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from common.api import caller_of, valid

from . import serializers as s
from . import services


class GenerateDrinkView(APIView):
    """GenerateDrink. Returns an unsaved recipe; save it with POST /catalog/drinks/ (source=ai_generated)."""

    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "generate_drink"  # 10/min per user or IP (settings)

    @extend_schema(request=s.GenerateDrinkSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request):
        data = valid(s.GenerateDrinkSerializer, request)
        recipe = services.generate_drink(caller_of(request), data["storeId"], data["size"], data["iceLevel"])
        return Response(recipe)


class RecommendationsView(APIView):
    """GetRecommendations for the signed-in user. Each drink is a GetMenu() entry plus a `reason`."""

    permission_classes = [IsAuthenticated]

    @extend_schema(parameters=[s.RecommendationsQuerySerializer], responses=OpenApiTypes.OBJECT)
    def get(self, request):
        q = valid(s.RecommendationsQuerySerializer, request, request.query_params)
        caller = caller_of(request)
        return Response({"drinks": services.get_recommendations(caller, caller, q["storeId"], q["limit"])})


class DrinkTrendsView(APIView):
    """GetDrinkTrends. Staff get the full report; anyone else gets a store's popular menu drinks (Home page)."""

    permission_classes = [AllowAny]

    @extend_schema(parameters=[s.DrinkTrendsQuerySerializer], responses=OpenApiTypes.OBJECT)
    def get(self, request):
        q = valid(s.DrinkTrendsQuerySerializer, request, request.query_params)
        result = services.get_drink_trends(
            caller_of(request),
            q.get("storeId"),
            q.get("startDate"),
            q.get("endDate"),
            sort_by=q["sortBy"],
            limit=q["limit"],
        )
        return Response(result)


class PopularIngredientsView(APIView):
    """GetPopularIngredients for staff dashboards. Without storeId: every store the caller can see."""

    permission_classes = [IsAuthenticated]

    @extend_schema(parameters=[s.PopularIngredientsQuerySerializer], responses=OpenApiTypes.OBJECT)
    def get(self, request):
        q = valid(s.PopularIngredientsQuerySerializer, request, request.query_params)
        rows = services.get_popular_ingredients(
            caller_of(request),
            q.get("storeId"),
            q["startDate"],
            q["endDate"],
            category=q.get("category"),
            limit=q["limit"],
        )
        return Response({"ingredients": rows})
