"""Celery app for scheduled and background jobs (LLD: "Run by each store node every ...").

Start a worker with the scheduler built in (from codepop_backend/, Redis running):

    celery -A codepop_backend worker -B -l info              # macOS/Linux
    celery -A codepop_backend worker -B -l info --pool=solo  # Windows

Jobs live in each app's `tasks.py`. A periodic job is declared there, next to its code, in a
module-level `PERIODIC_TASKS` dict; `common.scheduling` gathers them into the beat schedule.
Nobody edits this file or settings to add a job.
"""

import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "codepop_backend.settings.dev")

app = Celery("codepop_backend")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()  # imports <app>.tasks for every installed app


@app.on_after_finalize.connect
def install_periodic_tasks(sender, **kwargs):
    """Build the beat schedule from every app's PERIODIC_TASKS."""
    from common.scheduling import collect_periodic_tasks

    sender.conf.beat_schedule = {**(sender.conf.beat_schedule or {}), **collect_periodic_tasks()}
