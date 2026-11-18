"""Sync contracts other apps call (Platform, Dev A). Phase 0 stubs with final signatures.

    delete_synced(obj)                  delete a synced row so the delete reaches other nodes
    known_store_fan_out(user, fetch)    run a read at each of the user's known stores and merge
    node_reconnected                    signal sent when this node gets back online

delete_synced is real (Sprint 2 week 1). The fan-out and reconnect hook get their bodies with the
outbox worker in week 2. Callers do not change.
"""

from collections.abc import Callable
from dataclasses import dataclass, field

from django.conf import settings
from django.db import router, transaction
from django.db.models.deletion import Collector
from django.dispatch import Signal

from .clock import clock

# Sent once each time this node reconnects after being offline (LLD ProcessQueuedPayments:
# "and as soon as the node reconnects"). Receivers: def handler(sender, **kwargs).
node_reconnected = Signal()


def delete_synced(obj) -> None:
    """Delete a synced row (preference, favorite, order item ...) so the delete reaches other nodes.

    Use this (or plain `obj.delete()`, which calls it for any SyncedModel) instead of
    `queryset.delete()`, which skips it. Rows the LLD says to deactivate or anonymize
    (users, stores, ingredients, drinks, machines, orders) are never deleted.

    In one transaction (LLD Conventions > Tombstones, Applying deletes from sync):
      - one outbox row for this delete; rows removed by CASCADE get no outbox row, since every
        node runs the same cascade itself
      - a tombstone for this row and for every synced row the cascade removes, all with the
        version of this delete
      - the delete itself
    """
    from .models import SyncedModel
    from .outbox import DELETE, is_applying_remote, record_change

    if not isinstance(obj, SyncedModel):
        obj.delete()
        return
    using = router.db_for_write(type(obj), instance=obj)
    with transaction.atomic(using=using):
        version = clock.now()
        collector = Collector(using=using)
        collector.collect([obj])
        removed = [inst for instances in collector.data.values() for inst in instances]
        for queryset in collector.fast_deletes:
            removed.extend(queryset)
        for row in removed:
            if isinstance(row, SyncedModel):
                write_tombstone(row._meta.db_table, row.pk, version)
        if not is_applying_remote():
            record_change(obj, DELETE, version=version)
        obj._delete_without_sync()


def write_tombstone(entity_type: str, entity_id, version: int) -> None:
    """Record a delete. A newer delete of a re-added row moves the tombstone's version forward."""
    from .models import SyncTombstone

    tomb, created = SyncTombstone.objects.select_for_update().get_or_create(
        entity_type=entity_type, entity_id=entity_id, defaults={"version": version}
    )
    if not created and version > tomb.version:
        tomb.version = version
        tomb.save(update_fields=["version"])


def is_tombstoned(entity_type: str, entity_id, version: int) -> bool:
    """True if a change with this version arrived after (or as) a newer delete of the row."""
    from .models import SyncTombstone

    return SyncTombstone.objects.filter(entity_type=entity_type, entity_id=entity_id, version__gte=version).exists()


@dataclass
class FanOutResult:
    items: list = field(default_factory=list)
    unreachable_store_ids: list = field(default_factory=list)


def known_store_fan_out(user, fetch: Callable[[object], list]) -> FanOutResult:
    """Run `fetch(store_id)` at each of `user`'s known stores and merge the results.

    `fetch` receives the store id and returns a list of items (already serialized). Stores that
    don't answer in time are listed in `unreachable_store_ids` (LLD GetOrderHistory).

    Phase 0 stub: only this node is asked.
    """
    # TODO(Sprint 2, Dev A): ask every known store's node in parallel, with a timeout.
    from users.models import Node

    store_id = Node.objects.filter(id=settings.NODE_ID).values_list("store_id", flat=True).first()
    return FanOutResult(items=list(fetch(store_id)))
