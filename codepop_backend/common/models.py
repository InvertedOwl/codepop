"""SyncedModel: the base class for every table the LLD marks as synced.

Every synced row has (LLD Conventions > Sync fields):
    id            UUID primary key (uuid4, or uuid5 for deterministic rows)
    updated_at    when the row last changed            (LLD: updatedAt)
    origin_node   the node that made the change        (LLD: originNodeId)
    version       hybrid logical clock value           (LLD: version)

Field naming rule for the whole codebase: the LLD's camelCase names become
snake_case model fields (homeStoreId -> home_store, a ForeignKey whose column is
home_store_id). Table names are the LLD's exactly (`userTable`, `orderTable`, ...).

Every save() writes a `syncOutbox` row in the same transaction (common/outbox.py), and
delete() goes through common.sync.delete_synced() so the delete gets a tombstone and an
outbox row. QuerySet.update(), QuerySet.delete() and bulk_create() skip both: use
common.sync.delete_synced() and common.outbox.record_changes() on those paths.
"""

import uuid

from django.conf import settings
from django.db import models, transaction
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
        from .outbox import CREATE, UPDATE, is_applying_remote, record_change

        adding = self._state.adding
        update_fields = kwargs.get("update_fields")
        if not adding and update_fields is not None and set(update_fields) <= self._local_only_fields():
            # Only a local cache changed (e.g. inventory.quantity): not a synced change, nothing to send.
            return super().save(*args, **kwargs)
        if adding and self.deterministic_id_fields:
            self.id = self.deterministic_id_for(*(getattr(self, f) for f in self.deterministic_id_fields))
        if not is_applying_remote():  # a peer's change keeps the peer's sync fields (LLD Conventions)
            self.stamp_sync_fields()
        if update_fields is not None:
            kwargs["update_fields"] = set(update_fields) | {"updated_at", "version", "origin_node"}
        with transaction.atomic():
            super().save(*args, **kwargs)
            record_change(self, CREATE if adding else UPDATE)

    def delete(self, *args, **kwargs):
        """Deletes go through delete_synced(): a tombstone plus an outbox row (LLD Tombstones)."""
        from .sync import delete_synced

        return delete_synced(self)

    def _delete_without_sync(self, *args, **kwargs):
        return super().delete(*args, **kwargs)

    @classmethod
    def _local_only_fields(cls) -> set:
        from .sync_tiers import LOCAL_ONLY_FIELDS

        return LOCAL_ONLY_FIELDS.get(cls._meta.db_table, set())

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


# ---------------------------------------------------------------------------
# Sync engine tables (LLD > System). Not synced themselves, so plain models.
# ---------------------------------------------------------------------------
class SyncOutbox(models.Model):
    """One change made on (or relayed through) this node, waiting to be sent to peers.

    `sequence` is a database identity column (see migration 0003): the order rows were added to
    this outbox. Peers' progress is tracked by sequence in SyncPeerState, not by version.
    """

    OPERATIONS = [("create", "create"), ("update", "update"), ("delete", "delete")]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    sequence = models.BigIntegerField(unique=True, editable=False, db_default=0)  # identity, see migration
    entity_type = models.CharField(max_length=64)
    entity_id = models.UUIDField()
    operation = models.CharField(max_length=6, choices=OPERATIONS)
    payload = models.JSONField()
    version = models.BigIntegerField()
    origin_node = models.ForeignKey("users.Node", on_delete=models.PROTECT, related_name="+")
    signature = models.TextField()
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "syncOutbox"
        ordering = ["sequence"]
        constraints = [
            models.CheckConstraint(
                condition=Q(operation__in=["create", "update", "delete"]), name="outbox_operation_valid"
            )
        ]

    def __str__(self):
        return f"#{self.sequence} {self.operation} {self.entity_type} {self.entity_id}"


class SyncTombstone(models.Model):
    """A deleted row, so a late change to it is ignored instead of bringing it back."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    entity_type = models.CharField(max_length=64)
    entity_id = models.UUIDField()
    version = models.BigIntegerField()  # version of the delete
    deleted_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "syncTombstone"
        constraints = [models.UniqueConstraint(fields=["entity_type", "entity_id"], name="tombstone_entity_unique")]

    def __str__(self):
        return f"tombstone {self.entity_type} {self.entity_id} v{self.version}"


class SyncPeerState(models.Model):
    """How far one peer has acknowledged this node's outbox."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    peer_node = models.OneToOneField("users.Node", on_delete=models.PROTECT, related_name="+")
    last_acked_sequence = models.BigIntegerField(default=0)
    last_contact_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "syncPeerState"

    def __str__(self):
        return f"peer {self.peer_node_id} acked #{self.last_acked_sequence}"


class SyncHeldChange(models.Model):
    """An incoming change that could not be applied yet because a row it refers to has not arrived
    (LLD Conventions > Sync order: "held and retried with a later batch"). Not in the LLD's table list:
    it is the sync engine's own working storage, like a queue, and is never synced."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    change = models.JSONField()  # the change exactly as received, signature included
    from_node = models.ForeignKey("users.Node", on_delete=models.PROTECT, related_name="+")
    error = models.TextField()
    attempts = models.PositiveIntegerField(default=1)
    received_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "syncHeldChange"
        ordering = ["received_at"]

    def __str__(self):
        return f"held {self.change.get('operation')} {self.change.get('entityType')} {self.change.get('entityId')}"


class SyncBulkChange(models.Model):
    """A large bulk write (a CSV import, a forecast run) whose outbox rows the sync worker writes later.

    Signing and saving 10,000 outbox rows takes longer than the import itself is allowed to (LLD: 10,000
    rows in under 2 seconds), so `common.outbox.record_changes` saves this one row instead, in the same
    transaction as the bulk write. The worker turns it into outbox rows (and deletes it) in one
    transaction, so no change is lost even if a process dies in between. Engine working storage, like
    syncHeldChange: not in the LLD's table list and never synced."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    entity_type = models.CharField(max_length=64)
    entity_ids = models.JSONField()  # list of row ids (strings)
    operation = models.CharField(max_length=6, choices=SyncOutbox.OPERATIONS)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "syncBulkChange"
        ordering = ["created_at"]

    def __str__(self):
        return f"{len(self.entity_ids)} {self.entity_type} {self.operation}s waiting for the outbox"


class AuditLog(SyncedModel):
    """LLD auditLog: append-only record of sensitive actions. Write it with common.events.audit().

    A database trigger (migration 0003) rejects UPDATE, DELETE and TRUNCATE, and `details` never
    holds personal data (events.audit strips it).
    """

    user = models.ForeignKey("users.User", on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    store = models.ForeignKey("users.Store", on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    action = models.CharField(max_length=64)
    entity_type = models.CharField(max_length=64)
    entity_id = models.UUIDField()
    details = models.JSONField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "auditLog"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["entity_type", "entity_id"], name="audit_entity")]

    def __str__(self):
        return f"{self.action} {self.entity_type} {self.entity_id}"

    def delete(self, *args, **kwargs):
        raise PermissionError("auditLog is append-only.")
