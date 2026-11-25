"""Whether the Celery job queue (the Redis broker) is reachable, for Dev F's apps that queue jobs from a request.

On Windows a refused connection to Redis takes about 4 seconds to fail, so queuing a job while Redis is down
would stall every request that sends a notification or a chat message. Callers check this first and fall back
(skip the push, or make the chat reply inline). The answer is cached for 30 seconds.
"""

import logging
import socket
from urllib.parse import urlparse

from django.conf import settings
from django.core.cache import cache

logger = logging.getLogger("codepop.notifications")

CACHE_KEY = "codepop:job-queue-reachable"
CACHE_SECONDS = 30
PROBE_TIMEOUT_SECONDS = 0.3


def job_queue_reachable() -> bool:
    if getattr(settings, "CELERY_TASK_ALWAYS_EAGER", False):
        return True  # jobs run inline; nothing to connect to
    cached = cache.get(CACHE_KEY)
    if cached is not None:
        return cached
    url = urlparse(settings.CELERY_BROKER_URL)
    try:
        with socket.create_connection((url.hostname or "127.0.0.1", url.port or 6379), timeout=PROBE_TIMEOUT_SECONDS):
            reachable = True
    except OSError:
        reachable = False
        logger.warning("The job queue (%s) is not reachable; background jobs fall back for now.", url.hostname)
    cache.set(CACHE_KEY, reachable, CACHE_SECONDS)
    return reachable
