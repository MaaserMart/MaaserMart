from django.apps import AppConfig


class ApprovalsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.approvals"
    label = "approvals"

    def ready(self):
        # §4.15's audit log: every decision, and every request an admin touches.
        from auditlog.registry import auditlog

        from .models import ApprovalRequest, EditRequest, NewCharityRequest, OwnerClaimRequest

        for model in (ApprovalRequest, NewCharityRequest, OwnerClaimRequest, EditRequest):
            auditlog.register(model)
