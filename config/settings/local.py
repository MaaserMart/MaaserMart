"""Local development: DEBUG on, console email unless SES is asked for, local queue."""

from .base import *  # noqa: F403
from .base import BASE_DIR, env

DEBUG = env.bool("DJANGO_DEBUG", default=True)
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=["localhost", "127.0.0.1"])

# Emails print to the terminal. Set LOCAL_SEND_REAL_EMAIL=true to send them
# through SES with the same SMTP settings production uses.
if env.bool("LOCAL_SEND_REAL_EMAIL", default=False):
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    EMAIL_HOST = env("EMAIL_HOST")
    EMAIL_PORT = env.int("EMAIL_PORT", default=587)
    EMAIL_HOST_USER = env("EMAIL_HOST_USER")
    EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD")
    EMAIL_USE_TLS = True
else:
    EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
# A filesystem broker and a worker started by ./dev.sh and ./live.sh, so tasks
# such as the chatbot answer and signup email really run in the background (D-120).
_CELERY_QUEUE = BASE_DIR / ".celery"
for _folder in ("processed", "control"):
    (_CELERY_QUEUE / _folder).mkdir(parents=True, exist_ok=True)
CELERY_BROKER_URL = env("CELERY_BROKER_URL", default="filesystem://")
CELERY_BROKER_TRANSPORT_OPTIONS = {
    "data_folder_in": str(_CELERY_QUEUE),
    "data_folder_out": str(_CELERY_QUEUE),
    "processed_folder": str(_CELERY_QUEUE / "processed"),
    "control_folder": str(_CELERY_QUEUE / "control"),
    "store_processed": True,
}
