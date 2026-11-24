"""Run the sync worker in a loop, without Celery (multi-node demos, Docker Compose, a quick test).

python manage.py sync_loop                 # every SYNC_INTERVAL_SECONDS until Ctrl+C
python manage.py sync_loop --once          # one run, then print what happened

With Celery running (`celery -A codepop_backend worker -B`), the same work runs as the periodic task
common.sync_push, so this command is not needed.
"""

import time

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import close_old_connections

from common import sync_engine


class Command(BaseCommand):
    help = "Send this node's changes to its peers every few seconds (the sync worker, without Celery)."

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true", help="Run once and exit.")
        parser.add_argument("--interval", type=float, default=None, help="Seconds between runs.")

    def handle(self, *args, once=False, interval=None, **options):
        interval = interval or settings.SYNC_INTERVAL_SECONDS
        self.stdout.write(f"Sync worker for node {settings.NODE_ID}, every {interval:g} s. Ctrl+C stops it.")
        while True:
            close_old_connections()
            try:
                result = sync_engine.push_all()
            except Exception as exc:  # keep the loop alive (database restarting, ...)
                self.stderr.write(f"sync run failed: {exc}")
            else:
                self._report(result, verbose=once)
            if once:
                return
            time.sleep(interval)

    def _report(self, result, verbose):
        for push in result.pushes:
            if push.error:
                self.stdout.write(self.style.WARNING(f"peer {push.peer_node_id}: unreachable ({push.error})"))
            elif push.sent or verbose:
                self.stdout.write(
                    f"peer {push.peer_node_id}: sent {push.sent}, acknowledged up to #{push.acked_sequence}"
                )
        if result.reconnected:
            self.stdout.write(self.style.SUCCESS("back online: node_reconnected sent"))
        if verbose:
            self.stdout.write(f"outbox rows deleted: {result.deleted}; held changes applied: {result.held_retried}")
