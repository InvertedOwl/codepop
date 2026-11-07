"""Settings for `manage.py test` and CI. Never needs a .env file."""

import os

# Safe, fixed values so the test suite runs on a fresh clone and in CI.
os.environ.setdefault("DJANGO_SECRET_KEY", "test-secret-key-not-for-production")
os.environ.setdefault("FIELD_ENCRYPTION_KEY", "kNKtEawFGCn4o4GAPSFk-LZ2ZSqEydxJcyZ9EXX8MpM=")
os.environ.setdefault("EMAIL_HASH_KEY", "test-email-hash-key")
os.environ.setdefault("NODE_ID", "00000000-0000-4000-8000-000000000001")

from .base import *  # noqa: E402,F401,F403

DEBUG = False
PAYMENT_PROVIDER = "fake"
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]  # fast tests only
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
REST_FRAMEWORK = {**REST_FRAMEWORK, "DEFAULT_THROTTLE_RATES": {"generate_drink": "1000/min"}}  # noqa: F405

# Background jobs run inline in tests: no Redis or worker needed.
CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True
AI_PROVIDER = "fake"
PUSH_PROVIDER = "fake"
