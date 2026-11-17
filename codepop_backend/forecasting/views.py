"""Supply Forecasting API."""

from django.core.files.uploadedfile import SimpleUploadedFile
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from common.api import caller_of, valid

from . import serializers as s
from . import services


class SupplyUsageImportsView(APIView):
    """ImportSupplyUsageCSV. Send the CSV as multipart form data in the `file` field, or as JSON
    {"fileName": "usage.csv", "content": "<the file's text>"} (what the app sends: its API client
    only speaks JSON). Both go through the same checks, including the .csv name and the 5 MB limit."""

    parser_classes = [JSONParser, MultiPartParser, FormParser]

    @extend_schema(
        request={
            "multipart/form-data": {"type": "object", "properties": {"file": {"type": "string", "format": "binary"}}},
            "application/json": s.CsvTextSerializer,
        },
        responses={201: OpenApiTypes.OBJECT},
    )
    def post(self, request):
        upload = request.FILES.get("file")
        if upload is None and "content" in request.data:
            data = valid(s.CsvTextSerializer, request)
            upload = SimpleUploadedFile(data["fileName"], data["content"].encode("utf-8"), content_type="text/csv")
        result = services.import_supply_usage_csv(caller_of(request), upload)
        return Response(result, status=status.HTTP_201_CREATED)


class ForecastRunsView(APIView):
    """RunSupplyForecast, started from the supply dashboard. Queued in the worker: 202, then poll GET forecasts."""

    @extend_schema(request=s.ForecastRunSerializer, responses={202: OpenApiTypes.OBJECT})
    def post(self, request):
        data = valid(s.ForecastRunSerializer, request)
        result = services.start_supply_forecast(caller_of(request), data.get("storeIds"), data.get("ingredientIds"))
        return Response(result, status=status.HTTP_202_ACCEPTED)


class ForecastsView(APIView):
    """GetSupplyForecast."""

    @extend_schema(parameters=[s.ForecastQuerySerializer], responses=OpenApiTypes.OBJECT)
    def get(self, request):
        q = valid(s.ForecastQuerySerializer, request, request.query_params)
        return Response(
            services.get_supply_forecast(
                caller_of(request),
                store_id=q.get("storeId"),
                ingredient_ids=q.get("ingredientIds"),
                start_date=q.get("startDate"),
                end_date=q.get("endDate"),
                group_by=q["groupBy"],
            )
        )


class SupplySchedulesView(APIView):
    """GetSupplySchedules (GET) and SaveSupplySchedule for a new schedule (POST)."""

    @extend_schema(parameters=[s.ScheduleQuerySerializer], responses=OpenApiTypes.OBJECT)
    def get(self, request):
        q = valid(s.ScheduleQuerySerializer, request, request.query_params)
        schedules = services.get_supply_schedules(
            caller_of(request), q.get("storeId"), q.get("supplyHubId"), q.get("ingredientIds")
        )
        return Response({"schedules": schedules})

    @extend_schema(request=s.SaveScheduleSerializer, responses={201: OpenApiTypes.OBJECT})
    def post(self, request):
        data = valid(s.SaveScheduleSerializer, request)
        return Response(_save(request, data), status=status.HTTP_201_CREATED)


class SupplyScheduleDetailView(APIView):
    """SaveSupplySchedule for an existing schedule (PUT) and DeleteSupplySchedule (DELETE)."""

    @extend_schema(request=s.SaveScheduleSerializer, responses=OpenApiTypes.OBJECT)
    def put(self, request, schedule_id):
        data = valid(s.SaveScheduleSerializer, request)
        return Response(_save(request, data, schedule_id))

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def delete(self, request, schedule_id):
        return Response({"deleted": services.delete_supply_schedule(caller_of(request), schedule_id)})


def _save(request, data, schedule_id=None):
    return services.save_supply_schedule(
        caller_of(request),
        store_id=data["storeId"],
        ingredient_id=data["ingredientId"],
        supply_hub_id=data["supplyHubId"],
        quantity=data["quantity"],
        frequency=data["frequency"],
        start_date=data.get("startDate"),
        schedule_id=schedule_id,
    )
