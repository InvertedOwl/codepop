"""Sync contracts other apps call (Platform, Dev A). Phase 0 stubs with final signatures.

    delete_synced(obj)                  delete a synced row so the delete reaches other nodes
    known_store_fan_out(user, fetch)    run a read at each of the user's known stores and merge
    node_reconnected                    signal sent when this node gets back online

Sprint 2 fills these in (syncTombstone, outbox worker, peer state). Callers do not change.
"""

from collections.abc import Callable
from dataclasses import dataclass, field

from django.conf import settings
from django.dispatch import Signal

# Sent once each time this node reconnects after being offline (LLD ProcessQueuedPayments:
# "and as soon as the node reconnects"). Receivers: def handler(sender, **kwargs).
node_reconnected = Signal()


def delete_synced(obj) -> None:
    """Delete a synced row (preference, favorite, order item ...) and record a tombstone.

    Use this instead of `obj.delete()` / `queryset.delete()` for any SyncedModel row, so other
    nodes learn about the delete. Rows the LLD says to deactivate or anonymize are never deleted.
    """
    # TODO(Sprint 2, Dev A): write a syncTombstone row in the same transaction.
    obj.delete()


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
