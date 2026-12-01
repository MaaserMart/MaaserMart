"""The Django admin's view of a Ticket: read only, like the approval requests.

A ticket's status decides whether the queue still shows it and whether the
submitter is answered, and only `services.resolve_ticket` sets the status while
it also emails the reply. Registering the model with the default `ModelAdmin`
would let an admin add a ticket the services would refuse or flip a status with
no email, so every field is read only and add and delete are off (issue #46/#47).
"""

from django.contrib import admin

from .models import Ticket


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    """Tickets are written by the help and report forms and answered in the queue."""

    list_display = ("id", "kind", "email", "status", "created", "responded", "closed")
    list_filter = ("kind", "status")
    search_fields = ("email", "body", "response")
    readonly_fields = tuple(field.name for field in Ticket._meta.fields)

    def has_add_permission(self, request, obj=None):
        """A ticket comes from the help or report form, never from the admin."""
        return False

    def has_delete_permission(self, request, obj=None):
        """Deleting one would lose the record of what was reported and answered."""
        return False
