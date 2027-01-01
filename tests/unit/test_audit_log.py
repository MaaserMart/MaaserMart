"""Every change the docs ask to be audited is in django-auditlog (§4.15, SRS 3.4.2)."""

import pytest
from auditlog.models import LogEntry
from auditlog.registry import auditlog
from django.urls import reverse

from apps.accounts.models import RoleAssignment
from tests.factories import CharityFactory, RoleAssignmentFactory, UserFactory

pytestmark = pytest.mark.django_db

AUDITED = {
    "User",
    "RoleAssignment",
    "RabbiProfile",
    "CharityOwner",
    "Charity",
    "Location",
    "Domain",
    "CharityDomain",
    "CharityLocation",
    "Link",
    "Review",
    "Haskama",
    "ApprovalRequest",
    "NewCharityRequest",
    "OwnerClaimRequest",
    "EditRequest",
    "Ticket",
    "Transaction",
}


def test_every_admin_touched_model_is_registered():
    registered = {model.__name__ for model in auditlog.get_models()}

    assert AUDITED <= registered
    # EVENT is the activity trail itself; logging it would log the log.
    assert "Event" not in registered


def test_a_member_writing_a_review_logs_who_wrote_it(client):
    """§4.15: guests' and members' reviews are auditable, with the actor."""
    member = RoleAssignmentFactory(role=RoleAssignment.Role.MEMBER).user
    charity = CharityFactory()
    client.force_login(member)

    client.post(reverse("charities:review", args=[charity.id]), {"rating": 5, "body": "Good"})

    entry = LogEntry.objects.get(content_type__model="review", action=LogEntry.Action.CREATE)
    assert entry.actor_id == member.id
    assert entry.object_id == charity.reviews.get().id


def test_a_password_is_never_in_the_user_log():
    """§4.15's log is an audit trail, not a copy of the credentials."""
    user = UserFactory()
    LogEntry.objects.filter(content_type__model="user").delete()

    user.set_password("a-brand-new-password-123")
    user.save(update_fields=["password"])
    assert not LogEntry.objects.filter(content_type__model="user").exists()

    user.first_name = "Chaim"
    user.save()
    entry = LogEntry.objects.get(content_type__model="user")
    assert "password" not in entry.changes
