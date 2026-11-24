"""Sync contracts other apps call (Platform, Dev A).

    delete_synced(obj)                          delete a synced row so the delete reaches other nodes
    known_store_fan_out(user, fetch, **params)  run a read at each of the user's known stores and merge
    fan_out_query                               decorator that lets a fetch function run on other nodes
    known_store_ids(user)                       the user's known stores (LLD User Management intro)
    node_reconnected                            signal sent when this node gets back online

The worker that moves changes between nodes is in common/sync_engine.py.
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


def delete_synced(obj, *, version=None) -> None:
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

    `version` is only passed by the sync engine, to apply a peer's delete with the peer's version.
    """
    from .models import SyncedModel
    from .outbox import DELETE, is_applying_remote, record_change

    if not isinstance(obj, SyncedModel):
        obj.delete()
        return
    using = router.db_for_write(type(obj), instance=obj)
    with transaction.atomic(using=using):
        version = version if version is not None else clock.now()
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


_FAN_OUT_QUERIES: dict[str, Callable] = {}


def fan_out_query(fetch: Callable) -> Callable:
    """Register a fetch function so other nodes may run it for this node (POST /api/v1/sync/query/).

        @fan_out_query
        def order_history_at(store_id, user, *, limit=50):
            return [order_to_dict(o) for o in Order.objects.filter(store_id=store_id, user=user)[:limit]]

        result = known_store_fan_out(user, order_history_at, limit=50)

    A registered fetch is called as fetch(store_id, user, **params), on whichever node holds the store's
    data; params must be JSON values. Only registered functions can be run by another node.
    """
    name = f"{fetch.__module__}.{fetch.__qualname__}"
    _FAN_OUT_QUERIES[name] = fetch
    fetch.fan_out_name = name
    return fetch


def fan_out_query_named(name: str) -> Callable | None:
    return _FAN_OUT_QUERIES.get(name)


def known_store_ids(user) -> list:
    """LLD User Management: the store of the node handling the request, the user's homeStoreId, their
    StaffAssignment stores, and, for a logistics_manager, every store in their region. In that order,
    without repeats."""
    from users import roles
    from users.models import Node, StaffAssignment, Store

    ids = []

    def add(store_id):
        if store_id and store_id not in ids:
            ids.append(store_id)

    add(Node.objects.filter(id=settings.NODE_ID).values_list("store_id", flat=True).first())
    if user is None:
        return ids
    add(user.home_store_id)
    for store_id in StaffAssignment.objects.filter(user=user).values_list("store_id", flat=True):
        add(store_id)
    if user.role == roles.LOGISTICS_MANAGER and user.region_id:
        # TODO(Sprint 3): the region's supply hub node too (LLD known stores); fetch takes a store id today.
        for store_id in Store.objects.filter(region_id=user.region_id).values_list("id", flat=True):
            add(store_id)
    return ids


def known_store_fan_out(user, fetch: Callable, **params) -> FanOutResult:
    """Run `fetch` at each of `user`'s known stores and merge the results (LLD GetOrderHistory,
    GetNotifications, GetChatMessages).

    For each store: this node answers if it is the store, otherwise the store's own node is asked (all in
    parallel, each with settings.SYNC_TIMEOUT_SECONDS). If that node can't be reached, this node answers
    from its backup copy when it is one of the store's peers. Otherwise the store is listed in
    `unreachable_store_ids`.

    `fetch` registered with @fan_out_query is called as fetch(store_id, user, **params) and can run on
    other nodes. A plain function is called as fetch(store_id) and only on this node, so stores held
    only elsewhere are listed as unreachable.
    """
    from concurrent.futures import ThreadPoolExecutor

    from users.models import Node

    from . import sync_config
    from .sync_transport import PeerUnreachable, post

    remote_name = getattr(fetch, "fan_out_name", None)

    def run_here(store_id):
        return list(fetch(store_id, user, **params) if remote_name else fetch(store_id))

    store_ids = known_store_ids(user)
    me = sync_config.this_node()
    held_here = {p.store_id for p in sync_config.peers() if p.store_id and p.region_id == me.region_id}
    book = sync_config.address_book()
    owners = {str(s): str(n) for s, n in Node.objects.filter(store_id__in=store_ids).values_list("store_id", "id")}

    result = FanOutResult()
    remote = {}
    for store_id in store_ids:
        url = book.get(owners.get(str(store_id), ""))
        if str(store_id) == str(me.store_id):
            result.items.extend(run_here(store_id))
        elif remote_name and url:
            remote[store_id] = url
        elif str(store_id) in held_here:
            result.items.extend(run_here(store_id))
        else:
            result.unreachable_store_ids.append(store_id)

    def ask(store_id, url):
        body = {"query": remote_name, "storeId": str(store_id), "userId": str(user.id) if user else None}
        return post(url, QUERY_PATH, {**body, "params": params}).get("items", [])

    if remote:
        with ThreadPoolExecutor(max_workers=min(8, len(remote))) as pool:
            futures = {store_id: pool.submit(ask, store_id, url) for store_id, url in remote.items()}
            for store_id, future in futures.items():
                try:
                    result.items.extend(future.result())
                except PeerUnreachable:
                    if str(store_id) in held_here:
                        result.items.extend(run_here(store_id))
                    else:
                        result.unreachable_store_ids.append(store_id)
    return result


QUERY_PATH = "/api/v1/sync/query/"
