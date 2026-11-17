"""Supply Forecasting API."""

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from common.api import caller_of

from . import services


class SupplyUsageImportsView(APIView):
    """ImportSupplyUsageCSV. Upload the CSV as multipart form data in the `file` field."""

    parser_classes = [MultiPartParser, FormParser]

    @extend_schema(
        request={
            "multipart/form-data": {"type": "object", "properties": {"file": {"type": "string", "format": "binary"}}}
        },
        responses={201: OpenApiTypes.OBJECT},
    )
    def post(self, request):
        result = services.import_supply_usage_csv(caller_of(request), request.FILES.get("file"))
        return Response(result, status=status.HTTP_201_CREATED)
