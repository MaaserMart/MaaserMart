"""Roles stack on member: nav tabs and the command for older accounts (D-YOSEF-stacked-roles)."""

import pytest
from django.core.management import call_command

from apps.accounts.models import RoleAssignment
from apps.approvals import services as approvals
from tests.factories import UserFactory
from tests.factories.accounts import RabbiProfileFactory, RoleAssignmentFactory
from tests.factories.charities import CharityFactory

pytestmark = pytest.mark.django_db

Role = RoleAssignment.Role
PAGE = "/charity/"


def member():
    return RoleAssignmentFactory(role=Role.MEMBER).user


def admin():
    return UserFactory(is_superuser=True, is_staff=True)


def tabs(client, user):
    client.force_login(user)
    return client.get(PAGE).content.decode()


def test_a_plain_member_has_no_role_tabs(client):
    page = tabs(client, member())
    for label in ("Rabbi dashboard", "Charity owner dashboard", ">Admin<", "My application"):
        assert label not in page


def test_a_visitor_has_no_role_tabs(client):
    assert "My application" not in client.get(PAGE).content.decode()


def test_a_pending_applicant_has_my_application(client):
    user = member()
    approvals.submit_owner_claim(user, CharityFactory().pk)
    assert 'href="/accounts/pending/">My application<' in tabs(client, user)


def test_a_rejected_applicant_keeps_my_application(client):
    user = member()
    approvals.submit_rabbi_request(user, "Moshe Cohen", "Rav")
    request_id = approvals.get_requests()[0].id
    approvals.decide_request(request_id, False, admin())
    assert ">My application<" in tabs(client, user)
    assert "wasn&#x27;t approved" in client.get("/accounts/pending/").content.decode()


def test_each_role_beside_member_gets_its_tab(client):
    user = RabbiProfileFactory().user
    RoleAssignmentFactory(user=user, role=Role.MEMBER)
    RoleAssignmentFactory(user=user, role=Role.CHARITY_OWNER)
    page = tabs(client, user)
    assert 'href="/dashboard/rabbi/">Rabbi dashboard<' in page
    assert 'href="/dashboard/owner/">Charity owner dashboard<' in page


def test_an_admin_gets_an_admin_tab(client):
    assert 'href="/dashboard/admin/">Admin<' in tabs(client, admin())


def test_the_command_gives_every_account_the_member_role_once(capsys):
    rabbi = RabbiProfileFactory().user
    roleless = UserFactory()
    boss = admin()
    already = member()
    call_command("give_member_role")
    call_command("give_member_role")
    for user in (rabbi, roleless, boss, already):
        assert RoleAssignment.objects.filter(user=user, role=Role.MEMBER).count() == 1
    assert RoleAssignment.objects.filter(user=rabbi, role=Role.RABBI).exists()
    out = capsys.readouterr().out
    assert "Gave the member role to 3 account(s)." in out
    assert "Gave the member role to 0 account(s)." in out


def test_the_apply_link_is_only_for_members_who_have_not_applied(client):
    user = member()
    client.force_login(user)
    assert "/accounts/apply/" in client.get("/dashboard/member/").content.decode()
    approvals.submit_owner_claim(user, CharityFactory().pk)
    assert "/accounts/apply/" not in client.get("/dashboard/member/").content.decode()


@pytest.mark.parametrize("path", ["/accounts/rabbi-signup/", "/accounts/owner-signup/"])
def test_the_signup_pages_point_an_existing_member_to_apply_from_their_account(client, path):
    page = client.get(path).content.decode()
    assert "different email" not in page
    assert 'href="/accounts/login/?next=/accounts/apply/"' in page
