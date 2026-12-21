"""The dev seed command every developer runs after setup (D-022, D-030, D-038)."""

from unittest import mock

import pytest
from django.core.management import CommandError, call_command

from apps.accounts.models import RoleAssignment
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


def test_each_seeded_account_has_exactly_its_own_role(settings):
    """No role is stacked on another (D-YOSEF-roles-separate)."""
    settings.DEBUG = True
    call_command("seed")

    def roles(username):
        rows = RoleAssignment.objects.filter(user__username=username)
        return set(rows.values_list("role", flat=True))

    assert roles("admin") == set()
    assert roles("owner1") == {"charity_owner"}
    assert roles("rabbi1") == {"rabbi"}
    assert roles("member1") == {"member"}


def test_second_run_is_refused_and_leaves_data_untouched(settings):
    settings.DEBUG = True
    call_command("seed")
    charity_ids = set(Charity.objects.values_list("id", flat=True))
    events = Event.objects.count()

    with pytest.raises(CommandError, match="empty database"):
        call_command("seed")

    assert set(Charity.objects.values_list("id", flat=True)) == charity_ids
    assert Event.objects.count() == events


def test_seed_logs_the_default_listing_order(settings):
    """D-108: the audit line is written after every seed."""
    settings.DEBUG = True
    with mock.patch("apps.charities.management.commands.log_listing_order.logger") as logger:
        call_command("seed")
    logger.info.assert_called_once()
    assert len(logger.info.call_args.args[-1]) == 18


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


def test_seed_refuses_a_database_that_is_not_local(settings):
    """The .env written for ./live.sh points at RDS; seed must not fill it (D-102).

    `patch.dict` and not `settings.DATABASES["default"]["HOST"] = ...`: the settings
    fixture restores the mapping it swapped, not a key changed inside it, so writing
    into the dict would leave pytest-django dropping the test database at an RDS host
    at the end of the run.
    """
    settings.DEBUG = True

    with mock.patch.dict(
        settings.DATABASES["default"],
        {"HOST": "maasermart-db.abc.us-east-2.rds.amazonaws.com"},
    ):
        with pytest.raises(CommandError, match="only runs on a local database"):
            call_command("seed")

    assert not Charity.objects.exists()
