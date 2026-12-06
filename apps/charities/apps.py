from django.apps import AppConfig


class CharitiesConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.charities"
    label = "charities"

    def ready(self):
        # §4.15's audit log: every field an admin (or an approved service) changes.
        from auditlog.registry import auditlog

        from .models import (
            Charity,
            CharityDomain,
            CharityLocation,
            Domain,
            Haskama,
            Link,
            Location,
            Review,
        )

        for model in (
            Charity,
            Location,
            Domain,
            CharityDomain,
            CharityLocation,
            Link,
            Review,
            Haskama,
        ):
            auditlog.register(model)
