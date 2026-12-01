"""The member dashboard and its actions are for the member role (D-YOSEF-member-check)."""

from types import SimpleNamespace

import pytest

from apps.accounts.models import RoleAssignment
from apps.events.models import Event
from tests.factories import UserFactory
from tests.factories.accounts import CharityOwnerFactory, RabbiProfileFactory, RoleAssignmentFactory
from tests.factories.charities import CharityFactory

pytestmark = pytest.mark.django_db

Role = RoleAssignment.Role
MEMBER_PAGE = "/dashboard/member/"


def member():
    return RoleAssignmentFactory(role=Role.MEMBER).user


def rabbi():
    return RabbiProfileFactory().user


def owner():
    user = CharityOwnerFactory().user
    RoleAssignmentFactory(user=user, role=Role.CHARITY_OWNER)
    return user


def admin():
    return UserFactory(is_superuser=True, is_staff=True)


def applicant():
    return UserFactory()


NOT_MEMBERS = [rabbi, owner, admin, applicant]
IDS = ["rabbi", "owner", "admin", "applicant"]


@pytest.mark.parametrize("who", NOT_MEMBERS, ids=IDS)
def test_the_member_page_is_not_found_without_the_member_role(client, who):
    client.force_login(who())
    assert client.get(MEMBER_PAGE).status_code == 404


def test_a_member_sees_the_page(client):
    client.force_login(member())
    assert client.get(MEMBER_PAGE).status_code == 200


def test_a_rabbi_who_is_also_a_member_sees_the_page(client):
    """Roles stack: the check is "has the member role", not "is only a member"."""
    user = rabbi()
    RoleAssignmentFactory(user=user, role=Role.MEMBER)
    client.force_login(user)
    assert client.get(MEMBER_PAGE).status_code == 200


def test_a_visitor_is_sent_to_log_in(client):
    response = client.get(MEMBER_PAGE)
    assert response.status_code == 302
    assert response.url.startswith("/accounts/login/")


@pytest.mark.parametrize("who", NOT_MEMBERS, ids=IDS)
def test_hiding_own_history_is_refused_without_the_member_role(client, who):
    user = who()
    event = Event.objects.create(user=user, charity=CharityFactory(), action="view")
    client.force_login(user)
    assert client.post(f"/dashboard/history/{event.pk}/hide/").status_code == 404
    assert client.post("/dashboard/history/clear/").status_code == 404
    event.refresh_from_db()
    assert not event.hidden_by_user


@pytest.mark.parametrize("who", NOT_MEMBERS, ids=IDS)
def test_rejecting_a_recommendation_is_refused_without_the_member_role(client, monkeypatch, who):
    client.force_login(who())
    charity = CharityFactory()
    # Even when the charity is offered, a non-member can't reject it.
    offered = (SimpleNamespace(id=charity.pk),)
    monkeypatch.setattr("apps.recommendations.services.recommend_for", lambda user_id: offered)
    assert client.post(f"/dashboard/recommendations/{charity.pk}/reject/").status_code == 404
    assert not Event.objects.filter(action="reject").exists()


def test_a_member_cannot_hide_another_members_history(client):
    """Swap test: the event id belongs to someone else."""
    mine, theirs = member(), member()
    event = Event.objects.create(user=theirs, charity=CharityFactory(), action="view")
    client.force_login(mine)
    assert client.post(f"/dashboard/history/{event.pk}/hide/").status_code == 404
    event.refresh_from_db()
    assert not event.hidden_by_user
