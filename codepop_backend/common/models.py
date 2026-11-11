"""SyncedModel: the base class for every table the LLD marks as synced.

Every synced row has (LLD Conventions > Sync fields):
    id            UUID primary key (uuid4, or uuid5 for deterministic rows)
    updated_at    when the row last changed            (LLD: updatedAt)
    origin_node   the node that made the change        (LLD: originNodeId)
    version       hybrid logical clock value           (LLD: version)

Field naming rule for the whole codebase: the LLD's camelCase names become
snake_case model fields (homeStoreId -> home_store, a ForeignKey whose column is
home_store_id). Table names are the LLD's exactly (`userTable`, `orderTable`, ...).

Sprint 2 adds the sync engine. It will hook into `save()`/`delete()` below to
write `syncOutbox` rows in the same transaction (see common/events.py).
"""

import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

from .clock import clock
from .ids import deterministic_uuid


class SyncedModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    updated_at = models.DateTimeField(default=timezone.now, editable=False)
    origin_node = models.ForeignKey("users.Node", on_delete=models.PROTECT, related_name="+", editable=False)
    version = models.BigIntegerField(editable=False)

    # Subclasses that use deterministic ids list the fields the id is built from,
    # e.g. ("user_id", "ingredient_id"). Those fields must never be updated.
    deterministic_id_fields: tuple[str, ...] = ()

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if self._state.adding and self.deterministic_id_fields:
            self.id = self.deterministic_id_for(*(getattr(self, f) for f in self.deterministic_id_fields))
        self.stamp_sync_fields()
        update_fields = kwargs.get("update_fields")
        if update_fields is not None:
            kwargs["update_fields"] = set(update_fields) | {"updated_at", "version", "origin_node"}
        super().save(*args, **kwargs)
        # TODO(Sprint 2, sync engine): write a syncOutbox row here, inside the caller's transaction.

    @classmethod
    def deterministic_id_for(cls, *values) -> uuid.UUID:
        return deterministic_uuid(cls._meta.db_table, *values)

    def stamp_sync_fields(self) -> None:
        """Set the sync fields for a change made on this node."""
        self.updated_at = timezone.now()
        self.version = clock.now()
        self.origin_node_id = settings.NODE_ID


class FakePaymentIntent(models.Model):
    """State for the offline fake payment provider (common/providers/payments.py).

    Not part of the LLD and never synced: it stands in for Stripe's servers
    during development, tests and demos.
    """

    STATUS_CHOICES = [
        ("requires_payment_method", "requires_payment_method"),
        ("processing", "processing"),
        ("succeeded", "succeeded"),
        ("canceled", "canceled"),
    ]

    id = models.CharField(primary_key=True, max_length=64)
    idempotency_key = models.CharField(max_length=128, unique=True)
    amount_cents = models.PositiveIntegerField()
    currency = models.CharField(max_length=3)
    status = models.CharField(max_length=32, choices=STATUS_CHOICES, default="requires_payment_method")
    metadata = models.JSONField(default=dict)
    refunded_cents = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "devFakePaymentIntent"

    def __str__(self):
        return f"{self.id} ({self.status})"


class CsvImport(SyncedModel):
    """LLD csvImport: one uploaded CSV file and its line-by-line validation result.

    Shared by ImportSupplyUsageCSV (forecasting) and ImportMaintenanceCSV (maintenance); the
    helpers that create and finish these rows are in common/csv.py. Rows are never deleted.
    """

    MAINTENANCE = "maintenance"
    SUPPLY_USAGE = "supply_usage"
    IMPORT_TYPES = [(MAINTENANCE, "Maintenance"), (SUPPLY_USAGE, "Supply usage")]

    VALIDATING = "validating"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    STATUSES = [(VALIDATING, "Validating"), (SUCCEEDED, "Succeeded"), (FAILED, "Failed")]

    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    import_type = models.CharField(max_length=12, choices=IMPORT_TYPES)
    file_name = models.CharField(max_length=255)
    status = models.CharField(max_length=10, choices=STATUSES, default=VALIDATING)
    errors = models.JSONField(null=True, blank=True)  # [{line, field, message}], only shown, never queried
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "csvImport"
        constraints = [
            models.CheckConstraint(
                condition=Q(import_type__in=["maintenance", "supply_usage"]), name="csv_import_type_valid"
            ),
            models.CheckConstraint(
                condition=Q(status__in=["validating", "succeeded", "failed"]), name="csv_import_status_valid"
            ),
            models.CheckConstraint(
                condition=~Q(status="failed") | Q(errors__isnull=False), name="csv_import_failed_has_errors"
            ),
        ]

    def __str__(self):
        return f"{self.file_name} ({self.status})"
