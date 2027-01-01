"""Settings shared by every environment. Secrets come from environment variables only."""

from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env()
environ.Env.read_env(BASE_DIR / ".env")

SECRET_KEY = env("DJANGO_SECRET_KEY")

# Password for the admin user that `manage.py seed` creates. Unset on purpose:
# locally the seed picks one at random and prints it (SEC4).
ADMIN_SEED_PASSWORD = env("ADMIN_SEED_PASSWORD", default="")
DEBUG = env.bool("DJANGO_DEBUG", default=False)
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=[])

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Audit log for every change an admin makes (§4.15, SRS 3.4.2).
    "auditlog",
    "apps.accounts",
    "apps.charities",
    "apps.events",
    "apps.approvals",
    "apps.support",
    "apps.tools",
    "apps.recommendations",
    "apps.chatbot",
    "apps.dashboards",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    # Records the acting user on each audited model save (§4.15).
    "auditlog.middleware.AuditlogMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                # The nav's links: only what a URL pattern actually resolves (B1).
                "apps.support.context_processors.nav",
                # Role dashboards and "My application" beside it (D-YOSEF-stacked-roles).
                "apps.accounts.context_processors.account_tabs",
            ],
        },
    },
]

DATABASES = {"default": env.db("DATABASE_URL")}
# Hosts that mean "this machine" rather than a server that can be stopped. Two
# things depend on this list: the wake gate below, which cannot wake a local
# database and should not try, and the test settings, which refuse anything else
# (D-096).
LOCAL_DATABASE_HOSTS = frozenset({"", "127.0.0.1", "localhost", "::1", "db", "postgres"})
DATABASE_HOST = DATABASES["default"].get("HOST") or ""
DATABASES["default"]["CONN_MAX_AGE"] = env.int("DATABASE_CONN_MAX_AGE", default=60)
# A stopped RDS instance does not refuse connections, it ignores them, so an
# untimed connect holds a worker until the OS gives up. Five seconds turns that
# into an error the wake gate can act on (D-070).
DATABASES["default"].setdefault("OPTIONS", {})["connect_timeout"] = env.int(
    "DATABASE_CONNECT_TIMEOUT", default=5
)
# A worker keeps a socket for `CONN_MAX_AGE` seconds. If the instance was stopped
# inside that window the socket is dead, and without this check the first
# request after a wake-up fails instead of reconnecting (D-070).
DATABASES["default"]["CONN_HEALTH_CHECKS"] = True

# Caches shared by every Gunicorn worker, so login lockout and rate-limit counters
# hold across workers and restarts. Needs `manage.py createcachetable` once per
# database, which makes both tables (D-YOSEF-shared-cache).
# A DatabaseCache over MAX_ENTRIES deletes its alphabetically lowest keys, live or
# not. Login failures and locks get their own table, so a flood of other keys
# (e.g. one rate-limit bucket per IP) can never delete a lock.
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.db.DatabaseCache",
        "LOCATION": "django_cache",
        "OPTIONS": {"MAX_ENTRIES": 100_000},
    },
    # The same table as `default`, under the name the rate limiter asks for
    # (D-YOSEF-shared-cache makes `default` the rate-limit table).
    "ratelimit": {
        "BACKEND": "django.core.cache.backends.db.DatabaseCache",
        "LOCATION": "django_cache",
        "OPTIONS": {"MAX_ENTRIES": 100_000},
    },
    "login": {
        "BACKEND": "django.core.cache.backends.db.DatabaseCache",
        "LOCATION": "login_cache",
        "OPTIONS": {"MAX_ENTRIES": 1_000_000},
    },
}

TRUSTED_PROXY_IPS = env.list("DJANGO_TRUSTED_PROXY_IPS", default=["127.0.0.1", "::1"])

AUTH_USER_MODEL = "accounts.User"
AUTHENTICATION_BACKENDS = ["apps.accounts.backends.CaseInsensitiveModelBackend"]

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

# Filter option lists are cached briefly so the sidebar does not read the whole
# domain and location tables on every listing request (audit P1, D-061). They live
# in the shared database cache, not in a per-process one: a LocMem copy meant every
# worker had its own sidebar, so a domain added a moment ago was missing on some
# workers and a deleted one was still offered on others (issue #64). Its own key
# prefix keeps the lists apart from the rate-limit buckets in the same table. The
# cache never stores users.
CACHES["options"] = {
    "BACKEND": "django.core.cache.backends.db.DatabaseCache",
    "LOCATION": "django_cache",
    "KEY_PREFIX": "options",
    "OPTIONS": {"MAX_ENTRIES": 10_000},
}

# The RDS wake gate's last answer about the instance (D-070). Per process, never
# the database: the gate runs before anything may touch a database that may be
# stopped, so a cache kept in that database would fail exactly when it is needed.
CACHES["rds"] = {
    "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
    "LOCATION": "maasermart-rds",
}

# --- RDS wake-up (D-070) -----------------------------------------------------
# The deployed database lives on RDS and is stopped when nobody is using it, so
# a request can arrive with nothing to connect to. When the instance identifier
# is set, every request first asks the AWS API whether it is up and starts it if
# it is not. Unset means the app never calls AWS, which is what local Postgres
# and the test suite want.
RDS_INSTANCE_ID = env("RDS_INSTANCE_ID", default="")
AWS_REGION = env("AWS_REGION", default="us-east-2")
# Cached status: a minute while the database is up (it stays up), seconds while
# it is not, so a page polling during a start sees the change.
DATABASE_WAKE_AVAILABLE_TTL = env.int("DATABASE_WAKE_AVAILABLE_TTL", default=60)
DATABASE_WAKE_WAKING_TTL = env.int("DATABASE_WAKE_WAKING_TTL", default=10)
# How long the waiting page asks a browser to wait before reloading.
DATABASE_WAKE_RETRY_AFTER = env.int("DATABASE_WAKE_RETRY_AFTER", default=15)
if RDS_INSTANCE_ID and DATABASE_HOST not in LOCAL_DATABASE_HOSTS:
    # Immediately after SecurityMiddleware, deliberately before SessionMiddleware:
    # the session store reads the database, so it has to run after this gate.
    #
    # The host matters as much as the ID: `.env` names the instance for ./live.sh, and
    # ./dev.sh serves the local Postgres with that same `.env`. With only the ID
    # checked, the gate asked AWS about a stopped instance and answered every page
    # with "the database is waking up" while the database it was serving was up.
    MIDDLEWARE.insert(1, "apps.support.middleware.DatabaseWakeMiddleware")

# Hosts a charity image may be loaded from, besides the repo's own static files
# (D-021, audit B8). An entry starting with "." allows subdomains. Empty means
# only repo-relative paths are allowed, which is the safe default.
CHARITY_IMAGE_HOSTS = env.list("CHARITY_IMAGE_HOSTS", default=[])

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Celery (broker is SQS in production; see prod.py; local uses the filesystem
# transport with its own worker, tests inline the task in conftest).
CELERY_BROKER_URL = env("CELERY_BROKER_URL", default="memory://")

DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="no-reply@maasermart.com")

# The chatbot's model (D-075, D-105). A built-in name ("openai", "deepseek",
# "openrouter", "fake") or the dotted path of a ChatProvider subclass. "fake"
# needs no key and no network; production defaults to "openrouter" in prod.py.
# An empty model means the provider's own default. Each provider reads its key
# from <NAME>_API_KEY.
CHATBOT_PROVIDER = env("CHATBOT_PROVIDER", default="fake")
CHATBOT_MODEL = env("CHATBOT_MODEL", default="")
CHATBOT_TIMEOUT_SECONDS = env.int("CHATBOT_TIMEOUT_SECONDS", default=30)
# Sampling and reply cap for a factual, cheap model (D-105): low temperature,
# a capped reply so it cannot ramble, reasoning off so a tool round stays fast.
CHATBOT_TEMPERATURE = env.float("CHATBOT_TEMPERATURE", default=0.2)
CHATBOT_MAX_TOKENS = env.int("CHATBOT_MAX_TOKENS", default=1000)
CHATBOT_REASONING = env("CHATBOT_REASONING", default="none")
OPENAI_API_KEY = env("OPENAI_API_KEY", default="")
DEEPSEEK_API_KEY = env("DEEPSEEK_API_KEY", default="")
OPENROUTER_API_KEY = env("OPENROUTER_API_KEY", default="")
# Questions per member per UTC day (§6.3 "chatbot limit"), and how long a
# question may wait before the panel says "couldn't get an answer" (D-076).
CHATBOT_DAILY_LIMIT = env.int("CHATBOT_DAILY_LIMIT", default=30)
CHATBOT_ANSWER_SECONDS = env.int("CHATBOT_ANSWER_SECONDS", default=120)
# Following one of a charity's own links (about, donate, contact): bounded so a
# slow or huge third-party site cannot hold up an answer, and cached so the same
# page is not fetched again for every question (D-119).
CHARITY_LINK_TIMEOUT_SECONDS = env.int("CHARITY_LINK_TIMEOUT_SECONDS", default=5)
CHARITY_LINK_MAX_BYTES = env.int("CHARITY_LINK_MAX_BYTES", default=200_000)
CHARITY_LINK_TEXT_CHARS = env.int("CHARITY_LINK_TEXT_CHARS", default=2500)
CHARITY_LINK_CACHE_SECONDS = env.int("CHARITY_LINK_CACHE_SECONDS", default=86400)

# Recommendation thresholds are provisional (§6.2.11 leaves tuning open).
# They are fractions of all qualifying history, including entries a member hid.
# The three tier bars are x, then x + the pair offset, then x + the single offset,
# so the ladder is 0.20 / 0.30 / 0.40 and a later tier is never the easier one (D-087).
RECOMMENDATIONS_MIN_HISTORY = env.int("RECOMMENDATIONS_MIN_HISTORY", default=3)
RECOMMENDATIONS_THRESHOLD = env.float("RECOMMENDATIONS_THRESHOLD", default=0.2)
RECOMMENDATIONS_SINGLE_OFFSET = env.float("RECOMMENDATIONS_SINGLE_OFFSET", default=0.2)
RECOMMENDATIONS_PAIR_OFFSET = env.float("RECOMMENDATIONS_PAIR_OFFSET", default=0.1)

# Recommendation audit data is private. Production supplies a restricted file
# handler; development/test discard it unless explicitly configured.
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"recommendation_null": {"class": "logging.NullHandler"}},
    "loggers": {
        "maasermart.recommendations.audit": {
            "handlers": ["recommendation_null"],
            "level": "INFO",
            "propagate": False,
        },
    },
}

# Where users write when they disagree with a decision (D-YOSEF-rabbi-signup).
SUPPORT_EMAIL = env("SUPPORT_EMAIL", default="support@maasermart.com")
