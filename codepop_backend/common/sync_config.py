"""Which other nodes this node knows about, from its configuration (LLD Conventions > Sync tiers:
"Which peers back up each store is set in each node's configuration, not in the database").

    settings.NODE_URLS    address book: "<node>=<base url>, ..."
    settings.SYNC_PEERS   the nodes this node sends its changes to (default: everyone in NODE_URLS)

<node> is a node id, `store:<store name>` or `hub:<region letter>`, so a setup can be written before the
node ids exist (they are created by the seed). Names are looked up in the `node`, `store` and `supplyHub`
tables, which every node holds (global tier).

    this_node() -> NodeInfo            this node, with its region
    address_book() -> {node_id: url}   every node in NODE_URLS that exists in the database
    peers() -> [NodeInfo]              the nodes this node pushes to, each with its url and region
    node_info(node_id) -> NodeInfo     any node, for routing and fan-out
"""

from dataclasses import dataclass
from uuid import UUID

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured


@dataclass(frozen=True)
class NodeInfo:
    node_id: str
    region_id: str | None
    store_id: str | None
    supply_hub_id: str | None
    url: str | None = None

    @property
    def is_hub(self) -> bool:
        return self.supply_hub_id is not None


def _node_rows():
    from users.models import Node

    return Node.objects.select_related("store", "supply_hub", "supply_hub__region")


def _info(node, url=None) -> NodeInfo:
    if node.store_id:
        region_id = node.store.region_id
    else:
        region_id = node.supply_hub.region_id
    return NodeInfo(
        node_id=str(node.id),
        region_id=str(region_id) if region_id else None,
        store_id=str(node.store_id) if node.store_id else None,
        supply_hub_id=str(node.supply_hub_id) if node.supply_hub_id else None,
        url=url,
    )


def resolve_node(name: str):
    """The Node row for a node id, `store:<store name>` or `hub:<region letter>`, or None."""
    name = name.strip()
    rows = _node_rows()
    if name.startswith("store:"):
        return rows.filter(store__name=name[len("store:") :].strip()).first()
    if name.startswith("hub:"):
        return rows.filter(supply_hub__region__name=name[len("hub:") :].strip()).first()
    try:
        UUID(name)
    except ValueError as exc:
        raise ImproperlyConfigured(f"{name!r} is not a node id, store:<name> or hub:<letter>.") from exc
    return rows.filter(id=name).first()


def _parse_urls(text: str) -> list[tuple[str, str]]:
    pairs = []
    for item in (text or "").split(","):
        if not item.strip():
            continue
        name, sep, url = item.partition("=")
        if not sep or not url.strip():
            raise ImproperlyConfigured(f"NODE_URLS entry {item!r} must look like <node>=<base url>.")
        pairs.append((name.strip(), url.strip().rstrip("/")))
    return pairs


def this_node() -> NodeInfo:
    node = _node_rows().filter(id=settings.NODE_ID).first()
    if node is None:
        raise ImproperlyConfigured(f"NODE_ID {settings.NODE_ID} has no row in the node table. Run the seed.")
    return _info(node)


def address_book() -> dict[str, str]:
    """{node_id: base url} for every configured node that exists. Unknown names are skipped, since a node
    may be configured before the seed (or a sync) has created its row."""
    book = {}
    for name, url in _parse_urls(settings.NODE_URLS):
        node = resolve_node(name)
        if node is not None and str(node.id) != str(settings.NODE_ID):
            book[str(node.id)] = url
    return book


def node_info(node_id) -> NodeInfo | None:
    node = _node_rows().filter(id=node_id).first()
    if node is None:
        return None
    return _info(node, address_book().get(str(node.id)))


def peers() -> list[NodeInfo]:
    book = address_book()
    if settings.SYNC_PEERS:
        wanted = []
        for name in settings.SYNC_PEERS:
            node = resolve_node(name)
            if node is not None and str(node.id) in book:
                wanted.append(str(node.id))
    else:
        wanted = list(book)
    rows = {str(n.id): n for n in _node_rows().filter(id__in=wanted)}
    return [_info(rows[node_id], book[node_id]) for node_id in wanted if node_id in rows]
