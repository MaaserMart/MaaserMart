"""Test runs: fast hashing, in-memory email, Celery inline. Uses DATABASE_URL (Postgres)."""

import os

from .base import *  # noqa: F403
from .base import MIDDLEWARE

DEBUG = False
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
CELERY_TASK_ALWAYS_EAGER = True
CELERY_BROKER_URL = "memory://"
# The suite never talks to AWS, whatever the developer's .env says, so no test
# can describe a status or start the instance that .env names (D-070). `base`
# already inserted the gate while importing, from the .env value, so it is set
# to empty *and* removed. The "installed when set" case is covered in
# test_prod_settings.py, which imports production in a subprocess.
RDS_INSTANCE_ID = ""
MIDDLEWARE = [mw for mw in MIDDLEWARE if not mw.endswith("DatabaseWakeMiddleware")]
# No test reaches a real model, whatever .env says (D-075).
CHATBOT_PROVIDER = "fake"
CHATBOT_MODEL = ""
OPENAI_API_KEY = ""
DEEPSEEK_API_KEY = ""

# A local database only. Every `.env` that ./live.sh set up points DATABASE_URL at
# RDS, and the suite used to silently create `test_maasermart` on the deployed
# instance: each query crossed the Atlantic, so the run took hours instead of
# minutes, and it wrote to the instance nobody meant to touch. Measured on
# 2026-12-07, one module of 12 tests: 9.9 s against the local cluster, 132 s
# against the RDS endpoint in `.env`. Refusing here turns that into one sentence
# instead of an unexplained slow suite; ALLOW_REMOTE_TEST_DB=1 is the escape
# hatch for anyone who really means it.
LOCAL_TEST_HOSTS = {"", "127.0.0.1", "localhost", "::1", "db", "postgres"}
# The host the app will actually dial, which `base` took from the environment or,
# when there is one, from `.env` — not from os.environ, which `.env` does not fill.
_db_host = DATABASES["default"].get("HOST") or ""  # noqa: F405
if _db_host not in LOCAL_TEST_HOSTS and os.environ.get("ALLOW_REMOTE_TEST_DB") != "1":
    raise RuntimeError(
        f"The test suite will not run against a remote database (DATABASE_URL host: {_db_host}).\n"
        "A run over the network is about 13 times slower and creates a test database on "
        "that server. Point DATABASE_URL at the local cluster, for example:\n"
        "  DATABASE_URL=postgres://maasermart@127.0.0.1:5433/maasermart_dev uv run pytest\n"
        "(./dev.sh starts that cluster.) To run against the remote database anyway, set "
        "ALLOW_REMOTE_TEST_DB=1."
    )
