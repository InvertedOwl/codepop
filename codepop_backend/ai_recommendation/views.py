"""AI Recommendation API."""

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny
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
