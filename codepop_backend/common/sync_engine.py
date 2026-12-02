"""The sync worker: sends this node's outbox to its peers and applies the batches peers send
(LLD Conventions, syncOutbox / syncTombstone / syncPeerState, Store-to-store sync, Offline stores).

Sending (`push_all`, every settings.SYNC_INTERVAL_SECONDS from Celery beat or `manage.py sync_loop`):
  0. Write the outbox rows of any big bulk write that deferred them (syncBulkChange).
  1. For each peer in the configuration, read the outbox rows after the peer's `lastAckedSequence`,
     oldest first, and keep the ones the peer should get, from each table's sync tier (`targets`).
  2. Send them as one signed batch (at most settings.SYNC_BATCH_SIZE changes). When the peer answers,
     move its `lastAckedSequence` past every row it was sent or does not need, and set `lastContactAt`.
     An idle peer gets an empty batch now and then as a heartbeat, so `lastContactAt` stays current.
  3. Delete outbox rows every peer has acknowledged.
  4. If no peer had been reached for settings.SYNC_OFFLINE_AFTER_SECONDS and one answers now, send
     `common.sync.node_reconnected` (queued payments, ...). The backlog then drains a few batches per run,
     oldest first, so a store coming back does not flood its peers.

Commit fence: `sequence` is handed out when a row is inserted, not when its transaction commits. If a
row with a lower sequence committed after a higher one, a sender reading "everything after #N" would skip
it forever. Each outbox row records its transaction id (migration 0004), and only rows whose transaction
is older than every transaction still running are read.

Receiving (`receive_batch`, from POST /api/v1/sync/batch/):
  - Each change must carry a valid signature from its origin node (not the relay's).
  - A change is ignored if a newer version of the row is already here, or if a tombstone is at least as
    new (LLD Tombstones). Ties are broken by origin node id (LLD Change order). So a change that arrives
    twice, or late, does nothing.
  - The batch is applied in one transaction with deferred foreign keys (LLD Sync order). If it fails,
    the changes are applied one at a time, and any that still fail (a parent row has not arrived, or a
    unique value clashes) are held in syncHeldChange and retried on every run.
  - Changes are applied with `applying_remote_changes()`, so they keep the origin's sync fields and are
    not echoed into this node's outbox. A relay node (settings.SYNC_RELAY, the supply hubs) copies
    global and shipment changes into its outbox unchanged to pass them on to other regions.
"""

import base64
import binascii
import hashlib
import logging
import uuid
from dataclasses import dataclass, field
from datetime import timedelta

from cryptography.exceptions import InvalidSignature
from django.apps import apps
from django.conf import settings
from django.db import DatabaseError, IntegrityError, connection, transaction
from django.db.models import JSONField
from django.utils import timezone

from . import sync_config, sync_tiers
from .clock import clock
from .encryption import EncryptedTextField
from .outbox import DELETE, applying_remote_changes, canonical_bytes, relay_change, write_outbox_rows
from .sync_transport import PeerBusy, PeerUnreachable, post

logger = logging.getLogger("codepop.sync")

BATCH_PATH = "/api/v1/sync/batch/"
MAX_BATCHES_PER_RUN = 4  # per peer; a reconnecting node drains its backlog over several runs
RELAYED_TIERS = {sync_tiers.GLOBAL, sync_tiers.SHIPMENT}

APPLIED, SKIPPED, HELD, REJECTED = "applied", "skipped", "held", "rejected"


# --------------------------------------------------------------------------------------------------
# Routing: which peers get a change
# --------------------------------------------------------------------------------------------------
def _shipment_region_ids(entity_type: str, payload: dict) -> set[str] | None:
    """Regions of a shipment's receiving store and, for a hub shipment, the hub. None if unknown."""
    from catalog.models import Shipment
    from users.models import Store, SupplyHub

    if entity_type == "shipmentItem":
        shipment = Shipment.objects.filter(id=payload.get("shipment_id")).values("store_id", "supply_hub_id").first()
        if shipment is None:
            return None
        store_id, hub_id = shipment["store_id"], shipment["supply_hub_id"]
    else:
        store_id, hub_id = payload.get("store_id"), payload.get("supply_hub_id")
    regions = set()
    if store_id:
        regions.update(str(r) for r in Store.objects.filter(id=store_id).values_list("region_id", flat=True))
    if hub_id:
        regions.update(str(r) for r in SupplyHub.objects.filter(id=hub_id).values_list("region_id", flat=True))
    return regions or None


def targets(entity_type, origin_node_id, payload, operation, me, peers) -> list:
    """The peers (sync_config.NodeInfo) that should receive one change.

    global       every peer
    shipment     peers in the receiving store's region and the hub's region
    store-local, regional, split (inventory)
                 peers in this node's region: the owner's backup peers and its supply hub
    Changes this node relays (made elsewhere) never go back to their origin node.
    """
    candidates = [p for p in peers if p.node_id != str(origin_node_id)]
    try:
        tier = sync_tiers.tier_of(entity_type)
    except KeyError:
        logger.warning("sync: %s has no sync tier; sending it to every peer", entity_type)
        return candidates
    if tier == sync_tiers.GLOBAL:
        return candidates
    if tier == sync_tiers.SHIPMENT:
        regions = None if operation == DELETE else _shipment_region_ids(entity_type, payload)
        if regions is None:
            return candidates  # a delete or an unknown shipment: safer to tell everyone
        return [p for p in candidates if p.region_id in regions]
    return [p for p in candidates if p.region_id == me.region_id]


# --------------------------------------------------------------------------------------------------
# Sending
# --------------------------------------------------------------------------------------------------
@dataclass
class PushResult:
    peer_node_id: str
    sent: int = 0
    acked_sequence: int = 0
    contacted: bool = False
    error: str | None = None


@dataclass
class RunResult:
    pushes: list = field(default_factory=list)
    deleted: int = 0
    held_retried: int = 0
    expanded: int = 0
    reconnected: bool = False
    skipped: bool = False


def pending_rows(after_sequence: int, limit: int):
    """Outbox rows after `after_sequence` whose transactions are finished (see "Commit fence")."""
    from .models import SyncOutbox

    return list(
        SyncOutbox.objects.filter(sequence__gt=after_sequence)
        .extra(
            where=["(xact_id < pg_snapshot_xmin(pg_current_snapshot()) OR xact_id = pg_current_xact_id_if_assigned())"]
        )
        .order_by("sequence")[:limit]
    )


def change_to_dict(row) -> dict:
    return {
        "sequence": row.sequence,
        "entityType": row.entity_type,
        "entityId": str(row.entity_id),
        "operation": row.operation,
        "payload": row.payload,
        "version": row.version,
        "originNodeId": str(row.origin_node_id),
        "signature": row.signature,
    }


def _next_batch(peer, after: int, me, peers):
    """(changes for `peer`, the sequence it may acknowledge up to) after `after`."""
    batch, position = [], after
    for row in pending_rows(after, settings.SYNC_BATCH_SIZE * 4):
        wanted = any(
            p.node_id == peer.node_id
            for p in targets(row.entity_type, row.origin_node_id, row.payload, row.operation, me, peers)
        )
        if wanted:
            if len(batch) == settings.SYNC_BATCH_SIZE:
                break
            batch.append(row)
        position = row.sequence
    return batch, position


def push_to_peer(peer, me, peers) -> PushResult:
    from .models import SyncPeerState

    state, _ = SyncPeerState.objects.get_or_create(peer_node_id=peer.node_id)
    result = PushResult(peer_node_id=peer.node_id, acked_sequence=state.last_acked_sequence)
    now = timezone.now()
    heartbeat_due = state.last_contact_at is None or (
        now - state.last_contact_at > timedelta(seconds=settings.SYNC_OFFLINE_AFTER_SECONDS / 3)
    )
    for _ in range(MAX_BATCHES_PER_RUN):
        batch, position = _next_batch(peer, state.last_acked_sequence, me, peers)
        if not batch and not heartbeat_due:
            if position != state.last_acked_sequence:  # nothing for this peer: just move past those rows
                state.last_acked_sequence = position
                state.save(update_fields=["last_acked_sequence"])
            break
        try:
            post(
                peer.url,
                BATCH_PATH,
                {"changes": [change_to_dict(r) for r in batch]},
                timeout=settings.SYNC_PUSH_TIMEOUT_SECONDS,
            )
        except PeerBusy as exc:  # reachable, still applying our last batch: try again next run
            result.error = str(exc)
            state.last_contact_at = timezone.now()
            state.save(update_fields=["last_contact_at"])
            result.contacted = True
            break
        except PeerUnreachable as exc:
            result.error = str(exc)
            logger.debug("sync: %s", exc)
            break
        state.last_acked_sequence = position
        state.last_contact_at = timezone.now()
        state.save(update_fields=["last_acked_sequence", "last_contact_at"])
        result.sent += len(batch)
        result.contacted = True
        heartbeat_due = False
        if len(batch) < settings.SYNC_BATCH_SIZE:
            break
    result.acked_sequence = state.last_acked_sequence
    return result


def cleanup_outbox(peers) -> int:
    """Delete outbox rows every peer has acknowledged. With no peers configured nothing is waiting for
    them, so every finished row is deleted (a single development node)."""
    from .models import SyncOutbox, SyncPeerState

    if not peers:
        rows = pending_rows(0, 100_000)
        if not rows:
            return 0
        return SyncOutbox.objects.filter(sequence__lte=rows[-1].sequence).delete()[0]
    acked = {
        str(node_id): sequence
        for node_id, sequence in SyncPeerState.objects.filter(peer_node_id__in=[p.node_id for p in peers]).values_list(
            "peer_node_id", "last_acked_sequence"
        )
    }
    low = min(acked.get(p.node_id, 0) for p in peers) if len(acked) == len(peers) else 0
    if low <= 0:
        return 0
    return SyncOutbox.objects.filter(sequence__lte=low).delete()[0]


def _was_offline(peers) -> bool:
    """True if peers have been reached before, but none for SYNC_OFFLINE_AFTER_SECONDS."""
    from .models import SyncPeerState

    contacts = [
        c
        for c in SyncPeerState.objects.filter(peer_node_id__in=[p.node_id for p in peers]).values_list(
            "last_contact_at", flat=True
        )
        if c is not None
    ]
    if not contacts:
        return False
    return timezone.now() - max(contacts) > timedelta(seconds=settings.SYNC_OFFLINE_AFTER_SECONDS)


def expand_bulk_changes(peers) -> int:
    """Turn each waiting syncBulkChange (a big bulk write) into outbox rows, oldest first. Each one is
    expanded and deleted in one transaction. With no peers there is no one to send them to, so they are
    just deleted. Returns how many outbox rows were written."""
    from .models import SyncBulkChange

    written = 0
    for bulk_id in SyncBulkChange.objects.order_by("created_at").values_list("id", flat=True):
        with transaction.atomic():
            bulk = SyncBulkChange.objects.select_for_update(skip_locked=True).filter(id=bulk_id).first()
            if bulk is None:  # another worker has it
                continue
            model = _model_for(bulk.entity_type)
            if peers and model is not None:
                for start in range(0, len(bulk.entity_ids), 2000):
                    ids = bulk.entity_ids[start : start + 2000]
                    if bulk.operation == DELETE:
                        objs = [model(pk=pk, version=clock.now()) for pk in ids]
                    else:
                        objs = list(model.objects.filter(pk__in=ids))
                    written += write_outbox_rows(objs, bulk.operation)
            bulk.delete()
    return written


def push_all() -> RunResult:
    """One run of the sync worker. Only one run happens at a time on a node (a PostgreSQL advisory lock):
    a run that starts while another is still sending returns at once with `skipped` set, so two Celery
    processes never send the same batch twice."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_try_advisory_lock(%s)", [_lock_key("sync-push")])
        if not cursor.fetchone()[0]:
            return RunResult(skipped=True)
    try:
        return _push_all()
    finally:
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_unlock(%s)", [_lock_key("sync-push")])


def _push_all() -> RunResult:
    from .sync import node_reconnected

    result = RunResult(held_retried=retry_held())
    peers = sync_config.peers()
    result.expanded = expand_bulk_changes(peers)
    if peers:
        me = sync_config.this_node()
        was_offline = _was_offline(peers)
        result.pushes = [push_to_peer(peer, me, peers) for peer in peers]
        if was_offline and any(p.contacted for p in result.pushes):
            result.reconnected = True
            logger.info("sync: back online; sending node_reconnected")
            node_reconnected.send(sender=push_all)
    result.deleted = cleanup_outbox(peers)
    return result


# --------------------------------------------------------------------------------------------------
# Receiving
# --------------------------------------------------------------------------------------------------
_MODELS: dict = {}


def _model_for(entity_type: str):
    """The synced model for an LLD table name, or None. Built once per process."""
    if not _MODELS:
        for model in apps.get_models():
            if hasattr(model, "stamp_sync_fields"):
                _MODELS[model._meta.db_table] = model
    return _MODELS.get(entity_type)


def _value_from_payload(model_field, value):
    if value is None:
        return None
    if isinstance(model_field, EncryptedTextField):
        return model_field.from_db_value(value, None, connection)  # the payload holds the ciphertext
    if isinstance(model_field, JSONField):
        return value
    return model_field.to_python(value)


def _signature_ok(change, ctx=None) -> bool:
    from users import keys

    body = canonical_bytes(
        change["entityType"], change["entityId"], change["operation"], change["payload"], change["version"]
    )
    if ctx is None:
        return keys.verify(change["originNodeId"], body, change["signature"])
    origin = str(change["originNodeId"])
    if origin not in ctx.keys:  # one key lookup per origin node per batch, not per change
        ctx.keys[origin] = keys.public_key_for(origin)
    key = ctx.keys[origin]
    if key is None or not change["signature"]:
        return False
    try:
        key.verify(base64.urlsafe_b64decode(str(change["signature"]).encode()), body)
    except (InvalidSignature, binascii.Error, ValueError):
        return False
    return True


class BatchContext:
    """What one batch needs from the database, loaded with a few queries up front instead of several per
    change: the rows the batch touches, their tombstones, and the origin nodes' keys."""

    def __init__(self, changes):
        from .models import SyncTombstone

        self.keys = {}
        self.rows = {}  # (entity_type, id) -> model instance
        self.tombstones = {}  # (entity_type, id) -> version
        ids_by_type = {}
        for change in changes:
            if isinstance(change, dict) and change.get("entityType") and change.get("entityId"):
                ids_by_type.setdefault(change["entityType"], set()).add(str(change["entityId"]))
        for entity_type, ids in ids_by_type.items():
            model = _model_for(entity_type)
            valid_ids = [i for i in ids if _is_uuid(i)]
            if model is None or not valid_ids:
                continue
            for obj in model.objects.filter(pk__in=valid_ids):
                self.rows[(entity_type, str(obj.pk))] = obj
            for entity_id, version in SyncTombstone.objects.filter(
                entity_type=entity_type, entity_id__in=valid_ids
            ).values_list("entity_id", "version"):
                self.tombstones[(entity_type, str(entity_id))] = version


def _is_uuid(value) -> bool:
    try:
        uuid.UUID(str(value))
    except ValueError:
        return False
    return True


def _is_newer(change, obj) -> bool:
    return (int(change["version"]), str(change["originNodeId"])) > (obj.version, str(obj.origin_node_id))


def apply_change(change: dict, ctx: BatchContext | None = None) -> str:
    """Apply one change from a peer. Returns APPLIED, SKIPPED (old or repeated) or REJECTED.
    `ctx` (from receive_batch) supplies rows, tombstones and keys already loaded for the batch."""
    from .sync import delete_synced, is_tombstoned, write_tombstone

    try:
        entity_type, entity_id = change["entityType"], str(change["entityId"])
        operation, version = change["operation"], int(change["version"])
    except (KeyError, TypeError, ValueError):
        return REJECTED
    if not _is_uuid(entity_id) or not _signature_ok(change, ctx):
        logger.warning(
            "sync: bad signature on %s %s from origin %s", entity_type, entity_id, change.get("originNodeId")
        )
        return REJECTED
    model = _model_for(entity_type)
    if model is None:
        return REJECTED
    clock.observe(version)
    key = (entity_type, entity_id)
    if ctx is None:
        if is_tombstoned(entity_type, entity_id, version):
            return SKIPPED
        obj = model.objects.filter(pk=entity_id).first()
    else:
        if ctx.tombstones.get(key, -1) >= version:
            return SKIPPED
        obj = ctx.rows.get(key)
    if obj is not None and not _is_newer(change, obj):
        return SKIPPED
    with applying_remote_changes():
        if operation == DELETE:
            if obj is None:
                write_tombstone(entity_type, entity_id, version)
            else:
                delete_synced(obj, version=version)
            if ctx is not None:
                ctx.rows.pop(key, None)
                ctx.tombstones[key] = max(version, ctx.tombstones.get(key, -1))
        else:
            instance = obj if obj is not None else model()
            payload = change["payload"]
            for model_field in model._meta.concrete_fields:
                if model_field.column in payload:
                    setattr(
                        instance, model_field.attname, _value_from_payload(model_field, payload[model_field.column])
                    )
            instance.save(force_insert=obj is None)
            if ctx is not None:
                ctx.rows[key] = instance
    if settings.SYNC_RELAY and str(change["originNodeId"]) != str(settings.NODE_ID):
        if sync_tiers.TIERS.get(entity_type) in RELAYED_TIERS:
            relay_change(change)
    return APPLIED


def _apply_checked(change) -> str:
    """apply_change in a savepoint, with foreign keys checked at the end. Raises on failure."""
    with transaction.atomic():
        outcome = apply_change(change)
        with connection.cursor() as cursor:
            cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
            cursor.execute("SET CONSTRAINTS ALL DEFERRED")
    return outcome


def _change_order(change):
    return (int(change.get("version") or 0), str(change.get("originNodeId")))


def _hold(change, from_node_id, error):
    from .models import SyncHeldChange

    exists = SyncHeldChange.objects.filter(
        change__entityId=change.get("entityId"), change__version=change.get("version")
    ).exists()
    if not exists:
        SyncHeldChange.objects.create(change=change, from_node_id=from_node_id, error=str(error)[:2000])


@dataclass
class BatchResult:
    received: int = 0
    counts: dict = field(default_factory=lambda: {APPLIED: 0, SKIPPED: 0, HELD: 0, REJECTED: 0})

    def as_dict(self):
        return {"received": self.received, **self.counts}


class ReceiverBusy(Exception):
    """This node is still applying an earlier batch from the same peer; the peer should retry later."""


def _lock_key(text: str) -> int:
    """A stable 63-bit key for a PostgreSQL advisory lock."""
    return int.from_bytes(hashlib.sha256(text.encode()).digest()[:8], "big") >> 1


def receive_batch(from_node_id, changes: list) -> BatchResult:
    """Apply a batch from a peer (LLD Sync order). Changes that can't be applied yet are held.

    Only one batch per sending node is applied at a time. If one is still running (the peer timed out and
    sent it again), this raises ReceiverBusy at once instead of queueing behind it; the view answers 503
    and the peer retries on its next run. Without this, repeated batches pile up waiting on each other's
    row locks until the database runs out of connections."""
    result = BatchResult(received=len(changes))
    ordered = sorted(changes, key=_change_order)
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_try_advisory_xact_lock(%s)", [_lock_key(f"sync-receive:{from_node_id}")])
            if not cursor.fetchone()[0]:
                raise ReceiverBusy(str(from_node_id))
        ctx = BatchContext(ordered)
        try:
            with transaction.atomic():
                outcomes = [apply_change(c, ctx) for c in ordered]
                with connection.cursor() as cursor:
                    cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
                    cursor.execute("SET CONSTRAINTS ALL DEFERRED")
        except (IntegrityError, DatabaseError):
            with connection.cursor() as cursor:
                cursor.execute("SET CONSTRAINTS ALL DEFERRED")
            outcomes = []
            for change in ordered:
                try:
                    outcomes.append(_apply_checked(change))
                except (IntegrityError, DatabaseError) as exc:
                    with connection.cursor() as cursor:
                        cursor.execute("SET CONSTRAINTS ALL DEFERRED")
                    _hold(change, from_node_id, exc)
                    outcomes.append(HELD)
    for outcome in outcomes:
        result.counts[outcome] += 1
    if result.counts[APPLIED]:
        retry_held()  # a parent row may have just arrived
    return result


def retry_held(limit: int = 500) -> int:
    """Try the held changes again, oldest first. Returns how many were applied (or found obsolete)."""
    from .models import SyncHeldChange

    done = 0
    for held in SyncHeldChange.objects.order_by("received_at")[:limit]:
        with transaction.atomic():
            try:
                _apply_checked(held.change)
            except (IntegrityError, DatabaseError) as exc:
                with connection.cursor() as cursor:
                    cursor.execute("SET CONSTRAINTS ALL DEFERRED")
                held.attempts += 1
                held.error = str(exc)[:2000]
                held.save(update_fields=["attempts", "error"])
                continue
            held.delete()
            done += 1
    return done
