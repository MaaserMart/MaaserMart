from django.apps import AppConfig


class AccountsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.accounts"
    label = "accounts"

    def ready(self):
        # §4.15's audit log: who changed an account, a role or an ownership row.
        # The password hash is left out of the log; an audit trail is not a backup.
        from auditlog.registry import auditlog

        from .models import CharityOwner, RabbiProfile, RoleAssignment, User

        auditlog.register(User, exclude_fields=["password"])
        auditlog.register(RoleAssignment)
        auditlog.register(RabbiProfile)
        auditlog.register(CharityOwner)
