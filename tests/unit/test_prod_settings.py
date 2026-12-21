"""Production settings and the Celery wiring (audit T4).

Nearly everything else in the suite runs on `config.settings.test`. These two
guards are the ones whose failure would only appear at deploy time — a typo in a
condition means either a production boot with a development secret, or a deploy
that refuses to start for no reason. The settings are imported in a subprocess
so the reload cannot leak into (or be leaked by) the settings the rest of the
suite is using.
"""

import os
import subprocess
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]

GOOD_ENV = {
    "DJANGO_SECRET_KEY": "s" * 40,
    "DJANGO_ALLOWED_HOSTS": "maasermart.com",
    "EMAIL_HOST": "email-smtp.us-east-1.amazonaws.com",
    "EMAIL_HOST_USER": "smtp-user",
    "EMAIL_HOST_PASSWORD": "smtp-pass",
    # S1: production refuses a database URL that would connect in clear text.
    "DATABASE_URL": "postgres://user:pass@db.example.com:5432/app?sslmode=require",
}


def _run_script(snippet: str, **overrides) -> subprocess.CompletedProcess:
    """Run Python in a clean interpreter with production's environment."""
    env = {
        key: value for key, value in os.environ.items() if not key.startswith(("DJANGO_", "RDS_"))
    }
    env["DJANGO_LOG_DIR"] = str(BASE_DIR / "logs")
    env.update(GOOD_ENV)
    # Base settings also read the developer's `.env` when there is one, and this
    # file asserts what an *unset* RDS_INSTANCE_ID does. Pinning it empty keeps
    # that assertion about the settings rather than about whose machine ran it.
    env["RDS_INSTANCE_ID"] = ""
    env.update(overrides)
    return subprocess.run(
        [sys.executable, "-c", snippet],
        cwd=BASE_DIR,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def _import_prod(**overrides) -> subprocess.CompletedProcess:
    """Import `config.settings.prod` in a clean interpreter and report the result."""
    return _run_script("import config.settings.prod", **overrides)


def test_prod_settings_import_with_a_real_secret():
    result = _import_prod()

    assert result.returncode == 0, result.stderr


def test_prod_settings_refuse_a_development_secret():
    result = _import_prod(DJANGO_SECRET_KEY="insecure-development-key-change-me")

    assert result.returncode != 0
    assert "DJANGO_SECRET_KEY must be a real secret" in result.stderr


def test_prod_settings_refuse_a_short_secret():
    result = _import_prod(DJANGO_SECRET_KEY="too-short")

    assert result.returncode != 0
    assert "DJANGO_SECRET_KEY must be a real secret" in result.stderr


def test_prod_settings_refuse_no_allowed_hosts():
    result = _import_prod(DJANGO_ALLOWED_HOSTS="")

    assert result.returncode != 0
    assert "DJANGO_ALLOWED_HOSTS must be set" in result.stderr


def test_prod_settings_refuse_a_database_url_without_ssl():
    """S1: psycopg does not ask for TLS unless the URL says so."""
    result = _import_prod(DATABASE_URL="postgres://user:pass@db.example.com:5432/app")

    assert result.returncode != 0
    assert "sslmode" in result.stderr


def test_prod_settings_accept_a_verifying_ssl_mode():
    result = _import_prod(
        DATABASE_URL="postgres://user:pass@db.example.com:5432/app?sslmode=verify-full"
    )

    assert result.returncode == 0, result.stderr


def test_prod_serves_a_csp_and_preload_hsts(tmp_path):
    """SEC1: the header and the preload value are what the deploy actually gets."""
    snippet = (
        "import config.settings.prod as s\n"
        "print(s.CONTENT_SECURITY_POLICY)\n"
        "print(s.SECURE_HSTS_SECONDS)\n"
        "print(s.SECURE_HSTS_PRELOAD)\n"
        "print('apps.support.middleware.ContentSecurityPolicyMiddleware' in s.MIDDLEWARE)\n"
        "print(s.STORAGES['staticfiles']['BACKEND'])\n"
    )
    env = {key: value for key, value in os.environ.items() if not key.startswith("DJANGO_")}
    env.update(GOOD_ENV)
    env["DJANGO_LOG_DIR"] = str(tmp_path)
    result = subprocess.run(
        [sys.executable, "-c", snippet],
        cwd=BASE_DIR,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    policy, hsts, preload, middleware, storage = result.stdout.strip().splitlines()

    assert policy.startswith("default-src 'self'")
    assert int(hsts) >= 365 * 24 * 60 * 60  # the preload list's minimum
    assert preload == "True"
    assert middleware == "True"
    assert storage == "django.contrib.staticfiles.storage.ManifestStaticFilesStorage"


def test_prod_checks_the_rds_instance_before_the_session_reads_it():
    """D-070: the gate must run before anything whose first act is a query."""
    snippet = (
        "import config.settings.prod as s\n"
        "gate = 'apps.support.middleware.DatabaseWakeMiddleware'\n"
        "print(gate in s.MIDDLEWARE)\n"
        "print(s.MIDDLEWARE.index(gate)"
        " < s.MIDDLEWARE.index('django.contrib.sessions.middleware.SessionMiddleware'))\n"
    )
    result = _run_script(snippet, RDS_INSTANCE_ID="maasermart-db")

    assert result.returncode == 0, result.stderr
    installed, before_session = result.stdout.strip().splitlines()
    assert installed == "True"
    assert before_session == "True"


def test_prod_calls_no_aws_api_without_an_instance_identifier():
    """Unset means local Postgres, and the app never talks to AWS about it."""
    result = _run_script(
        "import config.settings.prod as s; "
        "print('apps.support.middleware.DatabaseWakeMiddleware' in s.MIDDLEWARE)"
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "False"


def test_email_tasks_retry_a_transport_failure():
    """C1: one SES throttle must not lose a code, a reset link or a decision."""
    from apps.accounts import tasks as accounts_tasks
    from apps.approvals import tasks as approvals_tasks

    for task in (
        accounts_tasks.send_signup_code,
        accounts_tasks.send_password_reset,
        accounts_tasks.send_notice,
        approvals_tasks.send_to_address,
    ):
        assert OSError in task.autoretry_for, task.name
        assert task.max_retries >= 1, task.name


def test_the_celery_app_is_configured_and_discovers_the_signup_task():
    """`config/__init__.py` imports this app, so a bad name breaks every command."""
    # Each app's tasks register on import; a test that runs alone must import them.
    from apps.chatbot import tasks as _chatbot_tasks  # noqa: F401
    from apps.support import tasks as _support_tasks  # noqa: F401
    from config.celery import app

    assert app.main == "maasermart"
    # Settings arrive through the CELERY_ namespace; the test settings ask for
    # an inline broker and eager tasks, and those are what the app must see.
    assert app.conf.broker_url == "memory://"
    assert app.conf.task_always_eager is True
    # The tasks so far: signup, password reset and admin decision mail.
    assert sorted(name for name in app.tasks if not name.startswith("celery.")) == [
        "apps.accounts.tasks.send_notice",
        "apps.accounts.tasks.send_password_reset",
        "apps.accounts.tasks.send_signup_code",
        "apps.approvals.tasks.send_to_address",
        "apps.chatbot.tasks.answer_question",
        "apps.support.tasks.send_ticket_email_code",
        "apps.support.tasks.send_ticket_reply",
    ]


def test_caddy_forwards_https_and_predeploy_logs_the_listing_order():
    """D-108/D-109: the deploy files carry the header and the audit step."""
    caddy = (BASE_DIR / "deploy" / "Caddyfile").read_text()
    predeploy = (BASE_DIR / "deploy" / "predeploy.sh").read_text()

    assert "header_up X-Forwarded-Proto https" in caddy
    assert "python manage.py log_listing_order" in predeploy


def test_prod_defaults_to_openrouter_and_the_aws_queue():
    """D-105: production uses OpenRouter and the SQS queue named in D-081."""
    result = _run_script(
        "import config.settings.prod as s\n"
        "print(s.CHATBOT_PROVIDER)\n"
        "print(s.CELERY_TASK_DEFAULT_QUEUE)\n"
        "print(s.CELERY_TASK_ALWAYS_EAGER)\n"
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip().splitlines() == ["openrouter", "maasermart-tasks", "False"]
