from datetime import UTC, datetime, time

from django.utils.dateparse import parse_date, parse_datetime
from rest_framework import serializers

from .models import MACHINE_STATUSES, MACHINE_TYPES


class MachineQuerySerializer(serializers.Serializer):
    storeId = serializers.UUIDField(required=False)
    statuses = serializers.CharField(required=False, help_text="Comma-separated, e.g. warning,error")
    dueWithinDays = serializers.IntegerField(required=False, min_value=0)

    def validate_statuses(self, value):
        return [s.strip() for s in value.split(",") if s.strip()]


class AddMachineSerializer(serializers.Serializer):
    storeId = serializers.UUIDField()
    machineType = serializers.CharField(max_length=64)
    operationalSince = serializers.DateField()
    # Durations are a number of seconds or text like "90 00:00:00" (days hours:minutes:seconds).
    maxWarningDuration = serializers.DurationField(required=False)
    maxErrorDuration = serializers.DurationField(required=False)
    maxServiceInterval = serializers.DurationField(required=False)


class SetMachineStatusSerializer(serializers.Serializer):
    status = serializers.CharField()
    notes = serializers.CharField(required=False, allow_blank=True)


class RetireMachineSerializer(serializers.Serializer):
    reason = serializers.CharField(required=False, allow_blank=True, default="")


class ScheduleQuerySerializer(serializers.Serializer):
    storeId = serializers.UUIDField(required=False)
    assignedToUserId = serializers.UUIDField(required=False)
    startDate = serializers.DateField(required=False)
    endDate = serializers.DateField(required=False)
    includeCompleted = serializers.BooleanField(required=False, default=False)


class ScheduleMaintenanceSerializer(serializers.Serializer):
    machineId = serializers.UUIDField()
    scheduledDate = serializers.DateField()
    assignedToUserId = serializers.UUIDField(required=False, allow_null=True)
    visitId = serializers.UUIDField(required=False, allow_null=True)
    notes = serializers.CharField(required=False, allow_blank=True)


class CancelMaintenanceSerializer(serializers.Serializer):
    reason = serializers.CharField(required=False, allow_blank=True, default="")


class PlanRepairRouteSerializer(serializers.Serializer):
    date = serializers.DateField()
    startLatitude = serializers.FloatField(required=False, allow_null=True)
    startLongitude = serializers.FloatField(required=False, allow_null=True)
    visitIds = serializers.ListField(child=serializers.UUIDField(), required=False)
    save = serializers.BooleanField(required=False, default=False)


class CsvTextSerializer(serializers.Serializer):
    """A CSV file sent as text in JSON (ImportMaintenanceCSV from the app)."""

    fileName = serializers.CharField(max_length=255)
    content = serializers.CharField(allow_blank=True, trim_whitespace=False)


class MaintenanceRowSerializer(serializers.Serializer):
    """One line of a maintenance CSV (LLD ImportMaintenanceCSV step 2).

    `context` holds the lookups built once per file, so checking a row never queries the database:
        stores  {lower-cased address: [Store, ...]} for active stores the caller may import for
        zones   {store id: the store's time zone}
        today   {store id: the store's local date}
        now     the time the import started
    """

    store_address = serializers.CharField()
    machine_type = serializers.CharField()
    operational_date = serializers.DateField(input_formats=["%Y-%m-%d"])
    status_date = serializers.CharField()
    status = serializers.CharField()

    def validate_store_address(self, value):
        stores = self.context["stores"].get(" ".join(value.split()).lower(), [])
        if not stores:
            raise serializers.ValidationError("None of your active stores has this address.")
        if len(stores) > 1:
            raise serializers.ValidationError("More than one store has this address.")
        return stores[0]

    def validate_machine_type(self, value):
        if value not in MACHINE_TYPES:
            raise serializers.ValidationError(f"Use one of: {', '.join(MACHINE_TYPES)}.")
        return value

    def validate_status(self, value):
        status = value.lower().replace("-", "_")  # the file uses repair-start, the table repair_start
        if status not in MACHINE_STATUSES:
            codes = ", ".join(s.replace("_", "-") for s in MACHINE_STATUSES)
            raise serializers.ValidationError(f"Use one of: {codes}.")
        return status

    def validate(self, attrs):
        store = attrs["store_address"]
        zone = self.context["zones"][store.id]
        if attrs["operational_date"] > self.context["today"][store.id]:
            raise serializers.ValidationError({"operational_date": "The date can't be in the future."})

        text = attrs["status_date"]
        when = parse_datetime(text)
        if when is None and (day := parse_date(text)) is not None:
            when = datetime.combine(day, time.min)
        if when is None:
            raise serializers.ValidationError({"status_date": "Use a date and time like 2026-11-01 14:30."})
        if when.tzinfo is None:
            when = when.replace(tzinfo=zone)  # a time without a zone is the store's local time
        if when > self.context["now"]:
            raise serializers.ValidationError({"status_date": "The date can't be in the future."})
        if when.astimezone(zone).date() < attrs["operational_date"]:
            raise serializers.ValidationError({"status_date": "This is before the machine's operational date."})
        attrs["status_date"] = when.astimezone(UTC)  # so adding a duration never shifts with daylight saving
        return attrs
