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


def record_change(obj, operation: str, *, version=None):
    """Add one outbox row for `obj`. Returns the row, or None while applying a peer's change."""
    if is_applying_remote():
        return None
    from users import keys

    from .models import SyncOutbox

    entity_type = obj._meta.db_table
    payload = {"id": str(obj.pk)} if operation == DELETE else payload_for(obj)
    version = version if version is not None else obj.version
    signature = keys.sign(canonical_bytes(entity_type, obj.pk, operation, payload, version))
    row = SyncOutbox(
        entity_type=entity_type,
        entity_id=obj.pk,
        operation=operation,
        payload=payload,
        version=version,
        origin_node_id=settings.NODE_ID,
        signature=signature,
    )
    row.save()
    return row


def record_changes(objs, operation: str):
    """Outbox rows for rows written without save() (bulk_create, QuerySet.update + refetch)."""
    return [record_change(obj, operation) for obj in objs]
