"""Machine Maintenance Module tables (LLD > Database tables > Machines and Maintenance). Owned by Dev E."""

from datetime import timedelta

from django.db import models
from django.db.models import Q

from common.models import SyncedModel

# The seven machine statuses (LLD machine.status).
MACHINE_STATUSES = (
    "normal",
    "repair_start",
    "repair_end",
    "warning",
    "error",
    "out_of_order",
    "schedule_service",
)

# Machine type codes. None of the design docs list them, so these were picked for now.
MACHINE_TYPES = ("soda_dispenser", "syrup_pump", "cream_dispenser", "ice_machine")

# LLD defaults are 3 months, 7 days and 6 months. DurationField has no months, so 90 and 180 days.
DEFAULT_MAX_WARNING_DURATION = timedelta(days=90)
DEFAULT_MAX_ERROR_DURATION = timedelta(days=7)
DEFAULT_MAX_SERVICE_INTERVAL = timedelta(days=180)


class Machine(SyncedModel):
    """LLD machine: one drink machine at a store.

    Machines are never deleted. RetireMachine sets is_active=False instead.
    """

    NORMAL = "normal"
    REPAIR_START = "repair_start"
    REPAIR_END = "repair_end"
    WARNING = "warning"
    ERROR = "error"
    OUT_OF_ORDER = "out_of_order"
    SCHEDULE_SERVICE = "schedule_service"
    STATUSES = [(s, s.replace("_", " ").capitalize()) for s in MACHINE_STATUSES]

    store = models.ForeignKey("users.Store", on_delete=models.PROTECT, related_name="machines")
    machine_type = models.CharField(max_length=64)
    status = models.CharField(max_length=16, choices=STATUSES)
    status_recorded_at = models.DateTimeField()
    is_shut_down = models.BooleanField(default=False)
    service_due_by = models.DateTimeField(null=True, blank=True)
    last_serviced_at = models.DateTimeField(null=True, blank=True)  # null until the first service
    operational_since = models.DateField()
    status_timer_started_at = models.DateTimeField(null=True, blank=True)
    max_warning_duration = models.DurationField(default=DEFAULT_MAX_WARNING_DURATION)
    max_error_duration = models.DurationField(default=DEFAULT_MAX_ERROR_DURATION)
    max_service_interval = models.DurationField(default=DEFAULT_MAX_SERVICE_INTERVAL)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "machine"
        indexes = [
            models.Index(fields=["store", "status"], name="machine_store_status_idx"),
            models.Index(fields=["service_due_by"], name="machine_service_due_by_idx"),
        ]
        constraints = [
            models.CheckConstraint(condition=Q(status__in=MACHINE_STATUSES), name="machine_status_valid"),
            models.CheckConstraint(
                condition=Q(max_warning_duration__gt=timedelta(0)), name="machine_max_warning_duration_positive"
            ),
            models.CheckConstraint(
                condition=Q(max_error_duration__gt=timedelta(0)), name="machine_max_error_duration_positive"
            ),
            models.CheckConstraint(
                condition=Q(max_service_interval__gt=timedelta(0)), name="machine_max_service_interval_positive"
            ),
        ]

    def __str__(self):
        return f"{self.machine_type} at {self.store_id} ({self.status})"
