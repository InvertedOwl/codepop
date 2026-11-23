"""Machine Maintenance API."""

from django.core.files.uploadedfile import SimpleUploadedFile
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from common.api import caller_of, valid

from . import serializers as s
from . import services


class MachinesView(APIView):
    """GetMachineStatuses (GET) and AddMachine (POST)."""

    permission_classes = [IsAuthenticated]

    @extend_schema(parameters=[s.MachineQuerySerializer], responses=OpenApiTypes.OBJECT)
    def get(self, request):
        q = valid(s.MachineQuerySerializer, request, request.query_params)
        result = services.get_machine_statuses(
            caller_of(request),
            store_id=q.get("storeId"),
            statuses=q.get("statuses"),
            due_within_days=q.get("dueWithinDays"),
        )
        return Response(result)

    @extend_schema(request=s.AddMachineSerializer, responses={201: OpenApiTypes.OBJECT})
    def post(self, request):
        data = valid(s.AddMachineSerializer, request)
        machine, visit = services.add_machine(
            caller_of(request),
            store_id=data["storeId"],
            machine_type=data["machineType"],
            operational_since=data["operationalSince"],
            max_warning_duration=data.get("maxWarningDuration"),
            max_error_duration=data.get("maxErrorDuration"),
            max_service_interval=data.get("maxServiceInterval"),
        )
        body = {"machine": services.machine_to_dict(machine), "visit": services.visit_to_dict(visit) if visit else None}
        return Response(body, status=status.HTTP_201_CREATED)


class MachineStatusView(APIView):
    """SetMachineStatus."""

    permission_classes = [IsAuthenticated]

    @extend_schema(request=s.SetMachineStatusSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request, machine_id):
        data = valid(s.SetMachineStatusSerializer, request)
        machine = services.set_machine_status(caller_of(request), machine_id, data["status"], data.get("notes"))
        return Response(machine)


class RetireMachineView(APIView):
    """RetireMachine."""

    permission_classes = [IsAuthenticated]

    @extend_schema(request=s.RetireMachineSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request, machine_id):
        data = valid(s.RetireMachineSerializer, request)
        machine, canceled = services.retire_machine(caller_of(request), machine_id, data["reason"])
        return Response({"machine": services.machine_to_dict(machine), "canceledVisitIds": canceled})


class VisitsView(APIView):
    """GetMaintenanceSchedule (GET) and ScheduleMaintenance (POST; send visitId to move or reassign a visit)."""

    permission_classes = [IsAuthenticated]

    @extend_schema(parameters=[s.ScheduleQuerySerializer], responses=OpenApiTypes.OBJECT)
    def get(self, request):
        q = valid(s.ScheduleQuerySerializer, request, request.query_params)
        result = services.get_maintenance_schedule(
            caller_of(request),
            store_id=q.get("storeId"),
            assigned_to_user_id=q.get("assignedToUserId"),
            start_date=q.get("startDate"),
            end_date=q.get("endDate"),
            include_completed=q["includeCompleted"],
        )
        return Response(result)

    @extend_schema(request=s.ScheduleMaintenanceSerializer, responses={201: OpenApiTypes.OBJECT})
    def post(self, request):
        data = valid(s.ScheduleMaintenanceSerializer, request)
        visit = services.schedule_maintenance(
            caller_of(request),
            data["machineId"],
            data["scheduledDate"],
            assigned_to_user_id=data.get("assignedToUserId"),
            visit_id=data.get("visitId"),
            notes=data.get("notes"),
        )
        return Response(visit, status=status.HTTP_200_OK if data.get("visitId") else status.HTTP_201_CREATED)


class CancelVisitView(APIView):
    """CancelMaintenance."""

    permission_classes = [IsAuthenticated]

    @extend_schema(request=s.CancelMaintenanceSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request, visit_id):
        data = valid(s.CancelMaintenanceSerializer, request)
        return Response(services.cancel_maintenance(caller_of(request), visit_id, data["reason"]))


class RepairRouteView(APIView):
    """PlanRepairRoute. A POST because `save` moves the visits to the planned day."""

    permission_classes = [IsAuthenticated]

    @extend_schema(request=s.PlanRepairRouteSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request):
        data = valid(s.PlanRepairRouteSerializer, request)
        route = services.plan_repair_route(
            caller_of(request),
            data["date"],
            start_latitude=data.get("startLatitude"),
            start_longitude=data.get("startLongitude"),
            visit_ids=data.get("visitIds"),
            save=data["save"],
        )
        return Response(route)


class MaintenanceImportsView(APIView):
    """ImportMaintenanceCSV. Send the CSV as multipart form data in the `file` field, or as JSON
    {"fileName": "machines.csv", "content": "<the file's text>"} (what the app sends: its API client
    only speaks JSON). Both go through the same checks, including the .csv name and the 5 MB limit."""

    permission_classes = [IsAuthenticated]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    @extend_schema(
        request={
            "multipart/form-data": {"type": "object", "properties": {"file": {"type": "string", "format": "binary"}}},
            "application/json": s.MaintenanceCsvTextSerializer,
        },
        responses={201: OpenApiTypes.OBJECT},
    )
    def post(self, request):
        upload = request.FILES.get("file")
        if upload is None and "content" in request.data:
            data = valid(s.MaintenanceCsvTextSerializer, request)
            upload = SimpleUploadedFile(data["fileName"], data["content"].encode("utf-8"), content_type="text/csv")
        result = services.import_maintenance_csv(caller_of(request), upload)
        return Response(result, status=status.HTTP_201_CREATED)
