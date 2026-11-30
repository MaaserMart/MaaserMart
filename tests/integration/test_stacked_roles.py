"""Roles stack on member: nav tabs and the command for older accounts (D-YOSEF-stacked-roles)."""

import pytest
from django.core.management import call_command

from apps.accounts.context_processors import account_tabs
from apps.accounts.models import RoleAssignment
from apps.approvals import services as approvals
from apps.approvals.models import ApprovalRequest
from tests.factories import NewCharityRequestFactory, UserFactory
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


# --- a role held without an application (seeded, or added in Django admin) ----

RABBI_FORM = {"display_name": "Moshe Cohen", "title": "Rav", "agree_hashkafa": "on"}


def member_with(*roles):
    user = member()
    for role in roles:
        RoleAssignmentFactory(user=user, role=role)
    return user


@pytest.mark.parametrize(
    ("role", "own", "own_dashboard", "other"),
    [
        (Role.RABBI, "/accounts/rabbi-application/", "/dashboard/rabbi/", "owner"),
        (Role.CHARITY_OWNER, "/accounts/owner-application/", "/dashboard/owner/", "rabbi"),
    ],
    ids=["rabbi", "owner"],
)
def test_a_role_already_held_is_not_offered_or_applied_for(client, role, own, own_dashboard, other):
    client.force_login(member_with(role))
    body = {**RABBI_FORM, "charity_id": CharityFactory().pk}
    assert client.get(own).url == own_dashboard
    assert client.post(own, body).url == own_dashboard
    assert not ApprovalRequest.objects.exists()
    page = client.get("/accounts/apply/").content.decode()
    assert f'href="{own}"' not in page
    assert f'href="/accounts/{other}-application/"' in page  # The other role is still open.
    assert client.get(f"/accounts/{other}-application/").status_code == 200


def test_someone_holding_both_roles_has_nothing_to_apply_for(client):
    client.force_login(member_with(Role.RABBI, Role.CHARITY_OWNER))
    assert client.get("/accounts/apply/").url == "/accounts/choose-dashboard/"
    assert "/accounts/apply/" not in client.get("/dashboard/member/").content.decode()


@pytest.mark.parametrize(
    ("submit", "path", "dashboard"),
    [
        ("submit_rabbi_request", "/accounts/rabbi-application/", "/dashboard/rabbi/"),
        ("submit_owner_claim", "/accounts/owner-application/", "/dashboard/owner/"),
    ],
)
def test_a_role_granted_while_the_form_was_open_goes_to_its_dashboard(
    client, monkeypatch, submit, path, dashboard
):
    granted = approvals.SubmitOutcome.ALREADY_GRANTED
    monkeypatch.setattr(approvals, submit, lambda *args: granted)
    client.force_login(member())
    body = {**RABBI_FORM, "charity_id": CharityFactory().pk}
    assert client.post(path, body).url == dashboard


@pytest.mark.parametrize(
    ("role", "words"), [(Role.RABBI, "rabbi"), (Role.CHARITY_OWNER, "charity owner")]
)
@pytest.mark.parametrize("held", [True, False], ids=["held", "taken away"])
def test_the_approved_page_points_to_a_dashboard_only_while_the_role_is_held(
    client, settings, role, words, held
):
    user = member()
    if role == Role.RABBI:
        approvals.submit_rabbi_request(user, "Moshe Cohen", "Rav")
    else:
        approvals.submit_owner_claim(user, CharityFactory().pk)
    approvals.decide_request(ApprovalRequest.objects.get().pk, True, admin())
    assert RoleAssignment.objects.filter(user=user, role=role).exists()
    if not held:
        RoleAssignment.objects.filter(user=user, role=role).delete()
    client.force_login(user)
    page = client.get("/accounts/pending/").content.decode()
    assert (f"Your {words} dashboard is in the menu" in page) is held
    assert (settings.SUPPORT_EMAIL in page) is not held


def test_the_status_page_works_for_an_approved_request_that_grants_no_role(client):
    """Seeded owners have these: approved new-charity requests."""
    user = member()
    NewCharityRequestFactory(
        approval_request__submitted_by=user,
        approval_request__status=ApprovalRequest.Status.APPROVED,
    )
    client.force_login(user)
    page = client.get("/accounts/pending/").content.decode()
    assert "no longer has" not in page


def test_the_nav_tabs_cost_no_query_until_a_template_shows_them(
    rf, django_assert_num_queries, django_assert_max_num_queries
):
    request = rf.get(PAGE)
    request.user = member()
    with django_assert_num_queries(0):
        context = account_tabs(request)
    with django_assert_max_num_queries(10) as first:
        assert not list(context["account_tabs"])
        assert context["can_apply"]
    assert len(first) > 0
    with django_assert_num_queries(0):  # Worked out once per request.
        assert not context["account_tabs"]
        assert context["can_apply"]


# --- who the signup and application pages send elsewhere ----------------------


@pytest.mark.parametrize("kind", ["rabbi", "owner"])
def test_a_logged_in_member_opening_a_role_signup_goes_to_its_application(client, kind):
    client.force_login(member())
    assert client.get(f"/accounts/{kind}-signup/").url == f"/accounts/{kind}-application/"


def test_a_logged_in_member_opening_the_member_signup_is_not_sent_to_an_application(client):
    client.force_login(member())
    assert client.get("/accounts/signup/").url == "/dashboard/member/"


@pytest.mark.parametrize("page", ["apply", "rabbi-application", "owner-application"])
def test_an_account_without_member_is_sent_away_from_applying(client, page):
    client.force_login(RoleAssignmentFactory(role=Role.RABBI).user)
    here = f"/accounts/{page}/"
    assert client.get(here).url == "/dashboard/rabbi/"
    # Not bounced back here by its own ?next=.
    assert client.get(here, {"next": here}).url == "/dashboard/rabbi/"
