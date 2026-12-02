"""Set up a node of a multi-node development setup (Docker Compose, or several nodes on one computer).
DEBUG only. The Docker Compose setup (docker/README.md) runs these for you.

Every node starts from a copy of the same seeded database, so ids match everywhere. Then each copy is
told which node it is, and the nodes trade public keys through a shared folder:

    python manage.py sync_dev become "store:CodePop Logan Main"   # writes NODE_ID_FILE, clears sync state
    python manage.py sync_dev trust --dir /keys --wait 120        # share this node's key, load the others'
    python manage.py sync_dev status                              # peers, outbox, held changes

In production a super_admin registers each node's public key (LLD RegisterStore); `trust` stands in for
that on development machines only.
"""

import time
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

PLACEHOLDER_KEYS = {"dev-placeholder-key", "test-key", ""}


class Command(BaseCommand):
    help = "Multi-node development helpers: become a node, trade keys, show sync status (DEBUG only)."

    def add_arguments(self, parser):
        sub = parser.add_subparsers(dest="action", required=True)
        become = sub.add_parser("become", help="Make this database copy a given node.")
        become.add_argument("node", help='Node id, "store:<store name>" or "hub:<region letter>".')
        trust = sub.add_parser("trust", help="Write this node's public key to --dir and load the others'.")
        trust.add_argument("--dir", required=True)
        trust.add_argument("--wait", type=float, default=0, help="Seconds to wait for every peer's key.")
        sub.add_parser("status", help="Show peers, outbox size and held changes.")

    def handle(self, *args, action, **options):
        if action != "status" and not settings.DEBUG:
            raise CommandError("sync_dev only runs with DEBUG on.")
        getattr(self, f"_{action}")(**options)

    def _become(self, node, **options):
        from common.models import SyncBulkChange, SyncHeldChange, SyncOutbox, SyncPeerState
        from common.sync_config import resolve_node

        if not settings.NODE_ID_FILE:
            raise CommandError("Set NODE_ID_FILE first; this command writes the node id there.")
        row = resolve_node(node)
        if row is None:
            raise CommandError(f"No node matches {node!r}. Seed the database first.")
        with transaction.atomic():
            # The copied database still holds the first node's sync state; this node starts clean.
            SyncOutbox.objects.all().delete()
            SyncPeerState.objects.all().delete()
            SyncHeldChange.objects.all().delete()
            SyncBulkChange.objects.all().delete()  # e.g. the seed's forecasts: every copy already has them
        Path(settings.NODE_ID_FILE).parent.mkdir(parents=True, exist_ok=True)
        Path(settings.NODE_ID_FILE).write_text(str(row.id))
        self.stdout.write(self.style.SUCCESS(f"This database is now node {row.id} ({row})."))

    def _trust(self, dir, wait, **options):
        from common.sync_config import address_book
        from users import keys
        from users.models import Node

        folder = Path(dir)
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{settings.NODE_ID}.pem").write_text(keys.public_key_pem())
        deadline = time.monotonic() + wait
        while True:
            loaded = self._load_keys(folder, Node, keys)
            missing = [n for n in address_book() if not (folder / f"{n}.pem").exists()]
            if not missing or time.monotonic() >= deadline:
                break
            time.sleep(1)
        self.stdout.write(f"Loaded {loaded} node key(s).")
        if missing:
            raise CommandError(f"No key yet from: {', '.join(missing)}")

    def _load_keys(self, folder, Node, keys):
        """Write each key file into its node row. A plain update: every node loads the same keys itself,
        so the change is not synced (and a peer could not check it before it trusts the key)."""
        loaded = 0
        for path in folder.glob("*.pem"):
            node_id, text = path.stem, path.read_text()
            try:
                key = keys.normalize_public_key(text)
            except Exception:
                continue
            loaded += Node.objects.filter(id=node_id).exclude(public_key=key).update(public_key=key)
        keys.forget_cached_key()
        return loaded

    def _status(self, **options):
        from common import sync_config
        from common.models import SyncHeldChange, SyncOutbox, SyncPeerState

        self.stdout.write(f"This node: {settings.NODE_ID}")
        states = {str(s.peer_node_id): s for s in SyncPeerState.objects.all()}
        for peer in sync_config.peers():
            state = states.get(peer.node_id)
            acked = state.last_acked_sequence if state else 0
            contact = state.last_contact_at.isoformat() if state and state.last_contact_at else "never"
            self.stdout.write(f"  peer {peer.node_id} {peer.url}: acknowledged #{acked}, last contact {contact}")
        self.stdout.write(f"Outbox rows waiting: {SyncOutbox.objects.count()}")
        self.stdout.write(f"Held incoming changes: {SyncHeldChange.objects.count()}")
