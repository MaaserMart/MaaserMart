from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from . import services
from .models import CharityOwner, RabbiProfile, RoleAssignment, User


@admin.register(CharityOwner)
class CharityOwnerAdmin(admin.ModelAdmin):
    """Keep the role in step with the rows an admin adds or removes here (C5).

    Approving an owner claim goes through the service, which grants the role.
    Editing the table directly used to skip that, so the dashboard and the role
    disagreed. Every write path that can change which charities someone owns
    re-runs the same sync.
    """

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        services.sync_charity_owner_role(obj.user_id)

    def delete_model(self, request, obj):
        user_id = obj.user_id
        super().delete_model(request, obj)
        services.sync_charity_owner_role(user_id)

    def delete_queryset(self, request, queryset):
        user_ids = set(queryset.values_list("user_id", flat=True))
        super().delete_queryset(request, queryset)
        for user_id in user_ids:
            services.sync_charity_owner_role(user_id)


admin.site.register(User, UserAdmin)
admin.site.register([RoleAssignment, RabbiProfile])
