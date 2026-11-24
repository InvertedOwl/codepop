from datetime import UTC, datetime, time

from django.utils.dateparse import parse_date, parse_datetime
from rest_framework import serializers

from common.csv import CsvRowError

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


class MaintenanceCsvTextSerializer(serializers.Serializer):
    """A CSV file sent as text in JSON (ImportMaintenanceCSV from the app)."""

    fileName = serializers.CharField(max_length=255)
    content = serializers.CharField(allow_blank=True, trim_whitespace=False)


def maintenance_row_check(context):
    """Makes the check for one line of a maintenance CSV (LLD ImportMaintenanceCSV step 2).

    A plain function, not a serializer: a serializer for every row was too slow for 10,000 rows.
    It reports the first problem on a line.

    `context` holds the lookups built once per file, so checking a row never queries the database:
        stores  {lower-cased address: [Store, ...]} for active stores the caller may import for
        zones   {store id: the store's time zone}
        today   {store id: the store's local date}
        now     the time the import started
    """
    stores_by_address, zones, today, now = context["stores"], context["zones"], context["today"], context["now"]
    status_codes = ", ".join(s.replace("_", "-") for s in MACHINE_STATUSES)

    def check(row, line):
        stores = stores_by_address.get(" ".join(row["store_address"].split()).lower(), [])
        if not stores:
            raise CsvRowError("store_address", "None of your active stores has this address.")
        if len(stores) > 1:
            raise CsvRowError("store_address", "More than one store has this address.")
        store = stores[0]

        if row["machine_type"] not in MACHINE_TYPES:
            raise CsvRowError("machine_type", f"Use one of: {', '.join(MACHINE_TYPES)}.")

        try:
            operational = datetime.strptime(row["operational_date"], "%Y-%m-%d").date()
        except ValueError:
            raise CsvRowError("operational_date", "Use a date like 2026-11-01.") from None
        if operational > today[store.id]:
            raise CsvRowError("operational_date", "The date can't be in the future.")

        status = row["status"].lower().replace("-", "_")  # the file uses repair-start, the table repair_start
        if status not in MACHINE_STATUSES:
            raise CsvRowError("status", f"Use one of: {status_codes}.")

        zone = zones[store.id]
        try:
            when = parse_datetime(row["status_date"])
            if when is None and (day := parse_date(row["status_date"])) is not None:
                when = datetime.combine(day, time.min)
        except ValueError:  # looks like a date but isn't one, such as 2026-02-30
            when = None
        if when is None:
            raise CsvRowError("status_date", "Use a date and time like 2026-11-01 14:30.")
        if when.tzinfo is None:
            when = when.replace(tzinfo=zone)  # a time without a zone is the store's local time
        if when > now:
            raise CsvRowError("status_date", "The date can't be in the future.")
        if when.astimezone(zone).date() < operational:
            raise CsvRowError("status_date", "This is before the machine's operational date.")

        return {
            "store_address": store,
            "machine_type": row["machine_type"],
            "operational_date": operational,
            "status_date": when.astimezone(UTC),  # so adding a duration never shifts with daylight saving
            "status": status,
        }

    return check
