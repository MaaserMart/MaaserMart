"""The dev seed command every developer runs after setup (D-022, D-030, D-038)."""

import pytest
from django.core.management import CommandError, call_command

from apps.accounts.models import RoleAssignment, User
from apps.approvals.models import ApprovalRequest, NewCharityRequest
from apps.charities.models import Charity, Haskama, Review
from apps.events.models import Event
from tests.factories import CharityFactory

pytestmark = pytest.mark.django_db


def test_seed_fills_an_empty_database(settings):
    settings.DEBUG = True
    call_command("seed")

    assert Charity.objects.count() == 21
    # The seed list holds real organizations, each appearing once.
    assert Charity.objects.values("name").distinct().count() == 21
    # No fabricated endorsements of real organizations.
    assert not Review.objects.exists()
    assert not Haskama.objects.exists()
    assert Event.objects.exists()
    approved_ids = set(
        NewCharityRequest.objects.filter(
            approval_request__status=ApprovalRequest.Status.APPROVED
        ).values_list("charity_id", flat=True)
    )
    visible_ids = set(Charity.objects.filter(is_visible=True).values_list("id", flat=True))
    assert len(approved_ids) == 18
    assert visible_ids == approved_ids
    published = Event.objects.filter(action=Event.Action.CHARITY_UPDATED)
    assert set(published.values_list("charity_id", flat=True)) == approved_ids


def test_every_seeded_account_is_a_member_beside_its_own_role(settings):
    """Roles stack on member (D-YOSEF-stacked-roles)."""
    settings.DEBUG = True
    call_command("seed")

    def roles(username):
        rows = RoleAssignment.objects.filter(user__username=username)
        return set(rows.values_list("role", flat=True))

    assert roles("admin") == {"member"}
    assert roles("owner1") == {"member", "charity_owner"}
    assert roles("rabbi1") == {"member", "rabbi"}
    assert roles("member1") == {"member"}
    assert not User.objects.exclude(role_assignments__role="member").exists()


def test_second_run_is_refused_and_leaves_data_untouched(settings):
    settings.DEBUG = True
    call_command("seed")
    charity_ids = set(Charity.objects.values_list("id", flat=True))
    events = Event.objects.count()

    with pytest.raises(CommandError, match="empty database"):
        call_command("seed")

    assert set(Charity.objects.values_list("id", flat=True)) == charity_ids
    assert Event.objects.count() == events


def test_seed_refuses_when_any_app_table_has_rows(settings):
    settings.DEBUG = True
    CharityFactory()
    with pytest.raises(CommandError, match="charities.Charity"):
        call_command("seed")
    assert Charity.objects.count() == 1


def test_seed_refuses_without_debug(settings):
    settings.DEBUG = False
    with pytest.raises(CommandError, match="DEBUG"):
        call_command("seed")
