from django.apps import AppConfig


class SupportConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.support"
    label = "support"

    def ready(self):
        # §4.15's audit log: who answered or closed a ticket.
        from auditlog.registry import auditlog

        from .models import Ticket

        auditlog.register(Ticket)
