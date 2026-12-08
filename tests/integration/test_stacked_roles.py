"""Roles are separate, and adding one is deliberate (D-YOSEF-roles-separate).

A member signup creates a member. A rabbi's or charity owner's signup creates an
account with no role; an admin's approval grants exactly that role. An account may
hold several roles (§2.4), but only by asking for each one.
"""

import pytest
from django.core.exceptions import PermissionDenied

from apps.accounts.models import RoleAssignment
from apps.accounts.services import submit_member_signup
from apps.approvals import services as approvals
from apps.approvals.models import ApprovalRequest
from apps.charities.services import save_review
from tests.factories import CharityFactory, UserFactory
from tests.factories.accounts import RabbiProfileFactory, RoleAssignmentFactory

pytestmark = pytest.mark.django_db

Role = RoleAssignment.Role
PAGE = "/charity/"


def member():
    return RoleAssignmentFactory(role=Role.MEMBER).user


def rabbi():
    return RabbiProfileFactory().user


def owner():
    return RoleAssignmentFactory(role=Role.CHARITY_OWNER).user


def admin():
    return UserFactory(is_superuser=True, is_staff=True)


def roles(user):
    return set(RoleAssignment.objects.filter(user=user).values_list("role", flat=True))


def tabs(client, user):
    client.force_login(user)
    return client.get(PAGE).content.decode()


# --- nothing stacks automatically -------------------------------------------


def test_a_member_signup_creates_only_a_member():
    outcome, user = submit_member_signup("sarah", "sarah@example.com", "!hashed!")
    assert outcome.value == "created"
    assert roles(user) == {"member"}


def test_approving_a_rabbi_grants_only_the_rabbi_role():
    user = UserFactory()
    approvals.submit_rabbi_request(user, "Moshe Cohen", "Rav")
    approvals.decide_request(ApprovalRequest.objects.get().pk, True, admin())
    assert roles(user) == {"rabbi"}


def test_approving_an_owner_grants_only_the_owner_role():
    user = UserFactory()
    approvals.submit_owner_claim(user, CharityFactory().pk)
    approvals.decide_request(ApprovalRequest.objects.get().pk, True, admin())
    assert roles(user) == {"charity_owner"}


def test_a_new_rabbi_is_not_a_member(client):
    user = rabbi()
    client.force_login(user)
    assert client.get("/dashboard/member/").status_code == 404
    assert client.get("/tools/").status_code == 404


def test_a_new_owner_is_not_a_member(client):
    user = owner()
    client.force_login(user)
    assert client.get("/dashboard/member/").status_code == 404
    assert client.get("/tools/").status_code == 404


# --- adding a role is deliberate ---------------------------------------------


def test_a_rabbi_can_add_the_member_role_without_an_email(client):
    user = rabbi()
    client.force_login(user)
    assert client.get("/accounts/member-signup/").status_code == 200
    assert client.post("/accounts/member-signup/").url == "/dashboard/member/"
    assert roles(user) == {"rabbi", "member"}
    assert client.get("/tools/").status_code == 200


def test_a_member_cannot_add_the_member_role_twice(client):
    user = member()
    client.force_login(user)
    assert client.get("/accounts/member-signup/").url == "/dashboard/member/"


# --- the nav -----------------------------------------------------------------


def test_a_member_with_a_second_role_gets_a_tab_beside_dashboard(client):
    """ "Dashboard" is the member's page; each extra role gets its own tab."""
    user = member()
    RoleAssignmentFactory(user=user, role=Role.RABBI)
    page = tabs(client, user)
    assert 'href="/dashboard/">Dashboard<' in page
    assert 'href="/dashboard/rabbi/">Rabbi dashboard<' in page


def test_a_rabbi_without_member_gets_no_second_link_to_the_same_page(client):
    page = tabs(client, rabbi())
    assert 'href="/dashboard/">Dashboard<' in page
    assert "Rabbi dashboard" not in page


def test_an_admin_gets_an_admin_tab(client):
    user = member()
    user.is_superuser = user.is_staff = True
    user.save(update_fields=["is_superuser", "is_staff"])
    assert 'href="/dashboard/admin/">Admin<' in tabs(client, user)


def test_a_roleless_account_is_offered_an_application(client):
    user = UserFactory()
    assert 'href="/accounts/apply/">Add a role<' in tabs(client, user)


def test_an_account_with_a_pending_application_has_my_application(client):
    user = UserFactory()
    approvals.submit_owner_claim(user, CharityFactory().pk)
    assert 'href="/accounts/pending/">My application<' in tabs(client, user)


# --- login and the chooser ---------------------------------------------------


@pytest.mark.parametrize(
    ("held", "path"),
    [
        (None, "/"),
        (Role.MEMBER, "/dashboard/member/"),
        (Role.RABBI, "/dashboard/rabbi/"),
        (Role.CHARITY_OWNER, "/dashboard/owner/"),
    ],
)
def test_one_role_or_none_goes_to_its_own_place(client, held, path):
    user = UserFactory()
    if held is not None:
        RoleAssignmentFactory(user=user, role=held)
    client.post("/accounts/login/", {"username": user.username, "password": "password"})
    assert client.session.get("_auth_user_id") is not None
    assert client.get("/dashboard/").url == path


def test_two_roles_get_the_chooser_unless_one_of_them_is_member(client):
    """A member's "Dashboard" is the member page; without one, two roles choose."""
    user = member()
    RoleAssignmentFactory(user=user, role=Role.RABBI)
    client.force_login(user)
    assert client.get("/dashboard/").url == "/dashboard/member/"
    other = rabbi()
    RoleAssignmentFactory(user=other, role=Role.CHARITY_OWNER)
    client.force_login(other)
    assert client.get("/dashboard/").url == "/accounts/choose-dashboard/"


# --- each permission asks for its own role -----------------------------------


def test_reviews_are_for_members_only(client):
    charity = CharityFactory()
    client.force_login(rabbi())
    assert client.get(f"/charity/{charity.id}/").status_code == 200
    assert b"Only members can write reviews" in client.get(f"/charity/{charity.id}/").content
    response = client.post(f"/charity/{charity.id}/review/", {"rating": 5})
    assert response.status_code == 403
    with pytest.raises(PermissionDenied):
        save_review(rabbi(), charity.id, 5)


def test_a_member_can_review(client):
    charity = CharityFactory()
    client.force_login(member())
    assert client.post(f"/charity/{charity.id}/review/", {"rating": 5}).status_code == 302


# --- what the app offers, and what it promises (D-098) -----------------------
# §6.2.2 makes the signup chooser the way to add a role the account does not hold
# ("a member cannot sign up for another member account, a rabbi cannot sign up for
# another rabbi account"), UC-02 says "allows members of one role to sign up for
# other roles", and §6.3.1 makes the maaser tools "access to members only".


def test_a_rabbi_is_offered_the_member_role(client):
    client.force_login(rabbi())

    page = client.get("/accounts/apply/").content.decode()

    assert 'href="/accounts/member-signup/"' in page


def test_a_rabbi_takes_the_offered_member_role_and_reaches_its_pages(client):
    """The route the audit found missing: nothing offered the member role to a rabbi."""
    user = rabbi()
    client.force_login(user)
    assert client.get("/tools/").status_code == 404
    assert client.get("/dashboard/member/").status_code == 404

    assert client.post("/accounts/member-signup/").url == "/dashboard/member/"

    assert client.get("/tools/").status_code == 200
    assert client.get("/dashboard/member/").status_code == 200


def test_the_apply_page_promises_nothing_it_does_not_give(client):
    """It used to say "You keep everything a member has" to an account with no member role."""
    client.force_login(rabbi())

    page = client.get("/accounts/apply/").content.decode()

    assert "everything a member has" not in page
    assert "haskama" in page  # each role's own page is what it names


def test_a_member_is_offered_the_roles_it_does_not_hold_and_not_its_own(client):
    client.force_login(member())

    page = client.get("/accounts/apply/").content.decode()

    assert 'href="/accounts/rabbi-application/"' in page
    assert 'href="/accounts/owner-application/"' in page
    assert 'href="/accounts/member-signup/"' not in page


def test_a_rabbi_without_the_member_role_is_not_offered_the_maaser_tools(client):
    """Offered and then answered 404, which is the dead end the nav was built to avoid."""
    page = tabs(client, rabbi())

    assert "Maaser tools" not in page


def test_a_member_is_offered_the_maaser_tools(client):
    assert "Maaser tools" in tabs(client, member())


def test_a_visitor_still_sees_the_maaser_tools(client):
    """§7.2 lists it in the bar, and a visitor clicking it gets the login page."""
    assert "Maaser tools" in client.get(PAGE).content.decode()


# --- a waiting application does not close every other door ------------------


def waiting_applicant():
    """An account whose rabbi application is on file (the one-application rule)."""
    user = UserFactory()
    approvals.submit_rabbi_request(user, "Moshe Cohen", "Rav")
    return user


def test_a_waiting_applicant_is_not_offered_the_role_that_waits(client):
    """One application per role (D-100): the waiting one is out, the others are not."""
    client.force_login(waiting_applicant())

    page = client.get("/accounts/apply/").content.decode()

    assert 'href="/accounts/member-signup/"' in page
    assert 'href="/accounts/rabbi-application/"' not in page
    assert 'href="/accounts/owner-application/"' in page


def test_a_waiting_applicant_can_add_the_member_role_and_use_its_pages(client):
    """The member role is not an application, so waiting for an admin must not block it."""
    user = waiting_applicant()
    client.force_login(user)

    assert client.post("/accounts/member-signup/").url == "/dashboard/member/"

    assert roles(user) == {"member"}
    assert client.get("/tools/").status_code == 200
