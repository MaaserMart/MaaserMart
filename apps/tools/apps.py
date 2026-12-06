from django.apps import AppConfig


class ToolsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.tools"
    label = "tools"

    def ready(self):
        # §4.15's audit log: a member's ledger is private, and an admin's change
        # to it is recorded. Only superusers can read the log (SRS 3.4.1-3.4.2).
        from auditlog.registry import auditlog

        from .models import Transaction

        auditlog.register(Transaction)
