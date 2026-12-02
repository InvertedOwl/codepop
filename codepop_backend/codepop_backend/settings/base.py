"""Settings shared by every environment.

All secrets and machine-specific values come from environment variables, which
are read from `codepop_backend/.env` when that file exists. Copy
`.env.example` to `.env` to get working development defaults.
"""

from datetime import timedelta
from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent.parent  # .../codepop_backend

env = environ.Env()
environ.Env.read_env(BASE_DIR / ".env")

# ---------------------------------------------------------------------------
# Core
# ---------------------------------------------------------------------------
SECRET_KEY = env("DJANGO_SECRET_KEY")
DEBUG = env.bool("DJANGO_DEBUG", default=False)
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=["localhost", "127.0.0.1"])

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Third party
    "rest_framework",
    "rest_framework_simplejwt",
    "corsheaders",
    "drf_spectacular",
    # CodePop modules (one Django app per LLD module)
    "common",
    "users",
    "catalog",
    "orders",
    "ai_recommendation",
    "chatbot",
    "maintenance",
    "forecasting",
    "notifications",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "codepop_backend.urls"
WSGI_APPLICATION = "codepop_backend.wsgi.application"
ASGI_APPLICATION = "codepop_backend.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

# ---------------------------------------------------------------------------
# Database (PostgreSQL only: the LLD relies on Postgres features)
# ---------------------------------------------------------------------------
DATABASES = {
    "default": env.db(
        "DATABASE_URL",
        default="postgres://postgres:password@127.0.0.1:5432/codepop_database",
    )
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---------------------------------------------------------------------------
# Users and passwords
# ---------------------------------------------------------------------------
AUTH_USER_MODEL = "users.User"
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Personal data (userTable.name / userTable.email) is encrypted at rest with
# Fernet. Email lookups use an HMAC-SHA256 of the normalized email.
FIELD_ENCRYPTION_KEY = env("FIELD_ENCRYPTION_KEY")
EMAIL_HASH_KEY = env("EMAIL_HASH_KEY")

# Version of the account agreement users must accept (AuthenticateUser step 6).
ACCOUNT_AGREEMENT_VERSION = env("ACCOUNT_AGREEMENT_VERSION", default="2026-11")
# Off until email confirmation is built (Should Have).
REQUIRE_EMAIL_CONFIRMATION = env.bool("REQUIRE_EMAIL_CONFIRMATION", default=False)

# ---------------------------------------------------------------------------
# Node identity (every store and supply hub runs its own node)
# ---------------------------------------------------------------------------
# UUID of the `node` row this server is. `manage.py seed` creates it. A multi-node setup can instead name a
# file holding the id (NODE_ID_FILE), which `manage.py sync_dev become` writes; the file wins when it exists.
NODE_ID_FILE = env("NODE_ID_FILE", default="")
NODE_ID = Path(NODE_ID_FILE).read_text().strip() if NODE_ID_FILE and Path(NODE_ID_FILE).exists() else env("NODE_ID")
# This node's private signing key (users.keys). Empty: codepop_backend/.node_keys/<NODE_ID>.pem.
NODE_PRIVATE_KEY_FILE = env("NODE_PRIVATE_KEY_FILE", default="")
# Sales tax rate for this node's store (Order service: tax lives in node config).
STORE_TAX_RATE = env.float("STORE_TAX_RATE", default=0.0725)

# Password for every account `manage.py seed` creates (development only).
SEED_PASSWORD = env("SEED_PASSWORD", default="CodePop-dev-2026!")

# ---------------------------------------------------------------------------
# External providers (see common/providers). "fake" never leaves the machine.
# ---------------------------------------------------------------------------
PAYMENT_PROVIDER = env("PAYMENT_PROVIDER", default="fake")  # fake | stripe
STRIPE_SECRET_KEY = env("STRIPE_SECRET_KEY", default="")
STRIPE_WEBHOOK_SECRET = env("STRIPE_WEBHOOK_SECRET", default="")
PAYMENT_CURRENCY = "usd"

EMAIL_BACKEND = env("EMAIL_BACKEND", default="django.core.mail.backends.console.EmailBackend")
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="CodePop <no-reply@codepop.test>")

AI_PROVIDER = env("AI_PROVIDER", default="fake")  # fake | dialogpt (Sprint 3)
PUSH_PROVIDER = env("PUSH_PROVIDER", default="fake")  # fake | fcm
FCM_CREDENTIALS_FILE = env("FCM_CREDENTIALS_FILE", default="")  # Firebase service-account JSON, for fcm

# ---------------------------------------------------------------------------
# Background jobs (Celery + Redis). Periodic jobs are declared in each app's tasks.py.
# ---------------------------------------------------------------------------
CELERY_BROKER_URL = env("REDIS_URL", default="redis://127.0.0.1:6379/0")
CELERY_TIMEZONE = "UTC"  # same as TIME_ZONE (LLD Conventions)
CELERY_TASK_ACKS_LATE = True  # a job that dies mid-run is retried, so every job must be safe to repeat
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
CELERY_TASK_ALWAYS_EAGER = env.bool("CELERY_TASK_ALWAYS_EAGER", default=False)  # run jobs inline, no Redis

# ---------------------------------------------------------------------------
# Store-to-store sync (common/sync_*.py). A node with no NODE_URLS has no peers: it works on its own and
# its outbox is cleared without sending (a single development node).
# ---------------------------------------------------------------------------
# Address book of the other nodes this node can reach, as comma-separated <node>=<base url> pairs.
# <node> is a node id, `store:<store name>` or `hub:<region letter>`, e.g.
#   NODE_URLS=store:CodePop Logan Main=http://store2:8000,hub:C=http://hubc:8000
NODE_URLS = env("NODE_URLS", default="")
# Which of those nodes this node sends its changes to (same <node> forms). Empty: every node in NODE_URLS.
SYNC_PEERS = env.list("SYNC_PEERS", default=[])
# Supply hubs relay global and shipment changes to the other regions' hubs (LLD Store-to-store sync).
SYNC_RELAY = env.bool("SYNC_RELAY", default=False)
SYNC_INTERVAL_SECONDS = env.float("SYNC_INTERVAL_SECONDS", default=2.0)  # LLD: "every second or two"
SYNC_BATCH_SIZE = env.int("SYNC_BATCH_SIZE", default=200)
SYNC_TIMEOUT_SECONDS = env.float("SYNC_TIMEOUT_SECONDS", default=3.0)  # one fan-out read from another node
SYNC_PUSH_TIMEOUT_SECONDS = env.float("SYNC_PUSH_TIMEOUT_SECONDS", default=30.0)  # one batch, applied by the peer
SYNC_OFFLINE_AFTER_SECONDS = env.float("SYNC_OFFLINE_AFTER_SECONDS", default=15.0)  # no peer reached for this long
SYNC_REQUEST_MAX_AGE_SECONDS = 120  # a signed node-to-node request older than this is refused (replays)
SYNC_TRANSPORT = "common.sync_transport.http_post"  # tests swap in a fake

# ---------------------------------------------------------------------------
# REST API
# ---------------------------------------------------------------------------
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ("users.authentication.CodePopJWTAuthentication",),
    "DEFAULT_PERMISSION_CLASSES": ("rest_framework.permissions.IsAuthenticated",),
    "DEFAULT_RENDERER_CLASSES": ("common.api.CodePopJSONRenderer", "rest_framework.renderers.BrowsableAPIRenderer"),
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "EXCEPTION_HANDLER": "common.errors.api_exception_handler",
    "DEFAULT_THROTTLE_RATES": {"generate_drink": "10/min"},
    "TEST_REQUEST_DEFAULT_FORMAT": "json",
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(days=env.int("JWT_LIFETIME_DAYS", default=7)),
    "ROTATE_REFRESH_TOKENS": False,
    "ALGORITHM": "HS256",  # Not used for login tokens: users.authentication signs them with the node key (EdDSA)
    "SIGNING_KEY": env("JWT_SIGNING_KEY", default=None) or SECRET_KEY,
    "USER_ID_FIELD": "id",
    "USER_ID_CLAIM": "user_id",
    "AUTH_HEADER_TYPES": ("Bearer",),
}

SPECTACULAR_SETTINGS = {
    "TITLE": "CodePop API",
    "DESCRIPTION": "Sprint 1 API. Function names in descriptions match the Low Level Design.",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
}

CORS_ALLOWED_ORIGINS = env.list(
    "CORS_ALLOWED_ORIGINS",
    default=["http://localhost:8081", "http://127.0.0.1:8081", "http://localhost:19006"],
)

CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}

# ---------------------------------------------------------------------------
# I18N / time / static
# ---------------------------------------------------------------------------
LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"  # All timestamps stored in UTC (LLD Conventions)
USE_I18N = True
USE_TZ = True
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "INFO"},
}
