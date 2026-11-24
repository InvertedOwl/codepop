"""Write changes to this node's sync outbox (LLD syncOutbox).

`SyncedModel.save()` and `common.sync.delete_synced()` call `record_change()` inside the same
transaction as the change itself, so a change and its outbox row are saved together or not at
all. The outbox worker (Sprint 2 week 2) sends the rows to peers.

Code that writes rows without `save()` (`bulk_create`, `QuerySet.update`) must call
`record_changes()` itself, or the change never leaves this node.

While a change from a peer is being applied (`applying_remote_changes()`), nothing is written:
the change is already in the origin node's outbox.
"""

import contextlib
import contextvars
import json

from django.conf import settings
from django.core.serializers.json import DjangoJSONEncoder

from .sync_tiers import LOCAL_ONLY_FIELDS

CREATE, UPDATE, DELETE = "create", "update", "delete"

_applying_remote = contextvars.ContextVar("codepop_applying_remote", default=False)


@contextlib.contextmanager
def applying_remote_changes():
    """Apply changes received from a peer without echoing them into this node's outbox."""
    token = _applying_remote.set(True)
    try:
        yield
    finally:
        _applying_remote.reset(token)


def is_applying_remote() -> bool:
    return _applying_remote.get()


def payload_for(obj) -> dict:
    """The row as JSON-safe column values, as stored in the database.

    Encrypted fields stay encrypted (their stored ciphertext is sent, never plaintext).
    Generated columns and local-only caches are left out.
    """
    skip = LOCAL_ONLY_FIELDS.get(obj._meta.db_table, set())
    data = {}
    for field in obj._meta.concrete_fields:
        if field.name in skip or getattr(field, "generated", False):
            continue
        value = field.get_prep_value(getattr(obj, field.attname))
        data[field.column] = value
    # Round-trip through the encoder so UUIDs, Decimals and datetimes become strings.
    return json.loads(json.dumps(data, cls=DjangoJSONEncoder))


def canonical_bytes(entity_type, entity_id, operation, payload, version) -> bytes:
    """What the origin node signs (LLD syncOutbox.signature)."""
    body = {
        "entityType": entity_type,
        "entityId": str(entity_id),
        "operation": operation,
        "payload": payload,
        "version": version,
    }
    return json.dumps(body, sort_keys=True, separators=(",", ":"), cls=DjangoJSONEncoder).encode()


def _outbox_row(obj, operation: str, version=None):
    from users import keys

    from .models import SyncOutbox

    entity_type = obj._meta.db_table
    payload = {"id": str(obj.pk)} if operation == DELETE else payload_for(obj)
    version = version if version is not None else obj.version
    signature = keys.sign(canonical_bytes(entity_type, obj.pk, operation, payload, version))
    return SyncOutbox(
        entity_type=entity_type,
        entity_id=obj.pk,
        operation=operation,
        payload=payload,
        version=version,
        origin_node_id=settings.NODE_ID,
        signature=signature,
    )


def record_change(obj, operation: str, *, version=None):
    """Add one outbox row for `obj`. Returns the row, or None while applying a peer's change."""
    if is_applying_remote():
        return None
    row = _outbox_row(obj, operation, version)
    row.save()
    return row


BULK_DEFER_THRESHOLD = 200  # bigger bulk writes get their outbox rows from the sync worker


def record_changes(objs, operation: str, *, batch_size=2000):
    """Outbox rows for rows written without save() (`bulk_create`, `QuerySet.update` + refetch).

    Call `stamp_sync_fields()` on each object before writing it, then this right after, inside the same
    transaction. The receiver treats "create" and "update" alike (it keeps the newer version), so an
    upsert can pass either.

    Up to BULK_DEFER_THRESHOLD objects get their outbox rows now, in one insert. A bigger write (a
    10,000-row CSV import) saves one syncBulkChange row instead, and the sync worker writes its outbox
    rows on its next run (common.sync_engine.expand_bulk_changes), so the import stays within its time
    limit. Either way the record of the change commits with the change. Returns the outbox rows written
    now ([] when deferred).
    """
    objs = list(objs)
    if is_applying_remote() or not objs:
        return []
    from .models import SyncBulkChange, SyncOutbox

    if len(objs) > BULK_DEFER_THRESHOLD:
        SyncBulkChange.objects.create(
            entity_type=objs[0]._meta.db_table, entity_ids=[str(o.pk) for o in objs], operation=operation
        )
        return []
    rows = [_outbox_row(obj, operation) for obj in objs]
    SyncOutbox.objects.bulk_create(rows, batch_size=batch_size)
    return rows


def write_outbox_rows(objs, operation: str, *, batch_size=2000) -> int:
    """Write outbox rows for `objs` now, however many (the sync worker's side of record_changes)."""
    from .models import SyncOutbox

    rows = [_outbox_row(obj, operation) for obj in objs]
    SyncOutbox.objects.bulk_create(rows, batch_size=batch_size)
    return len(rows)


def relay_change(change: dict):
    """Copy a change received from a peer into this node's outbox unchanged (origin, version and the
    origin's signature), so a relay node (a supply hub) passes it on to other regions."""
    from .models import SyncOutbox

    return SyncOutbox.objects.create(
        entity_type=change["entityType"],
        entity_id=change["entityId"],
        operation=change["operation"],
        payload=change["payload"],
        version=change["version"],
        origin_node_id=change["originNodeId"],
        signature=change["signature"],
    )
