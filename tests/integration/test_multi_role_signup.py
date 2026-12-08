"""One signup may ask for several roles at once (D-100).

The design doc's page inventory (§7.1.1) makes each signup page "create an account"
for its own role, and §6.2.2 lists the three pages; none of them says a signup may
ask for more than one. SRS 2.4 allows an account to hold several categories, so the
CEO's rule is that the choice is made once, on the page a visitor starts from: the
page names its own role and the "Also sign me up as" box adds the others. One code
covers them, the member role is granted at once, and every role an admin decides is
one application page each, in one batch.
"""

import re

import pytest
from django.core import mail

from apps.accounts.models import RoleAssignment, User
from apps.approvals.models import ApprovalRequest
from tests.factories import CharityFactory

pytestmark = pytest.mark.django_db

Role = RoleAssignment.Role

ACCOUNT = {
    "username": "dlevi",
    "email": "dlevi@example.com",
    "password": "a-long-pass-42",
    "agree": "on",
}
RABBI_SIGNUP = "/accounts/rabbi-signup/"
OWNER_SIGNUP = "/accounts/owner-signup/"
MEMBER_SIGNUP = "/accounts/member-signup/"
VERIFY = "/accounts/signup/verify/"
RABBI_FORM = {"display_name": "Moshe Cohen", "title": "Rav", "agree_hashkafa": "on"}


def start(client, page, also=()):
    """Fill in a signup page, ticking `also`, and type the emailed code."""
    client.post(page, {**ACCOUNT, "also": list(also)})
    code = re.search(r"\d{6}", mail.outbox[-1].body).group()
    return client.post(VERIFY, {"code": code})


def roles(username="dlevi"):
    user = User.objects.get(username=username)
    return sorted(RoleAssignment.objects.filter(user=user).values_list("role", flat=True))


# --- the fieldset ------------------------------------------------------------


def test_each_signup_page_offers_the_other_roles(client):
    page = client.get(RABBI_SIGNUP).content.decode()

    assert 'name="also"' in page
    assert 'value="charity_owner"' in page
    assert 'value="member"' in page
    assert 'value="rabbi"' not in page  # its own role is not offered again


def test_the_member_page_does_not_offer_the_member_role(client):
    page = client.get(MEMBER_SIGNUP).content.decode()

    assert 'value="rabbi"' in page
    assert 'value="charity_owner"' in page
    assert 'value="member"' not in page


# --- one role is unchanged ---------------------------------------------------


def test_one_role_still_means_one_page(client):
    start(client, RABBI_SIGNUP)
    assert roles() == []
    assert client.get("/accounts/rabbi-application/").status_code == 200


# --- several roles, one code -------------------------------------------------


def test_a_rabbi_who_also_asked_to_be_an_owner_walks_both_pages(client):
    """The queue is in the session, so the second application follows the first."""
    response = start(client, RABBI_SIGNUP, also=["charity_owner"])
    assert response.url == "/accounts/rabbi-application/"

    response = client.post("/accounts/rabbi-application/", RABBI_FORM)
    assert response.url == "/accounts/owner-application/"

    charity = CharityFactory()
    client.post("/accounts/owner-application/", {"charity_id": charity.pk})
    assert client.get("/accounts/pending/").status_code == 200

    requests = ApprovalRequest.objects.filter(submitted_by__username="dlevi")
    assert sorted(requests.values_list("kind", flat=True)) == ["owner_claim", "rabbi"]
    # One submission, one batch: the admin queue groups them (design §7.1.6).
    assert len({str(request.batch_id) for request in requests}) == 1


def test_the_member_role_is_granted_at_once_beside_a_role_that_waits(client):
    start(client, RABBI_SIGNUP, also=["member"])

    assert roles() == ["member"]
    assert client.get("/tools/").status_code == 200
    assert client.get("/dashboard/member/").status_code == 200
    assert client.get("/accounts/rabbi-application/").status_code == 200


def test_a_member_signup_can_ask_for_an_owner_page_too(client):
    response = start(client, MEMBER_SIGNUP, also=["charity_owner"])

    assert response.url == "/accounts/owner-application/"
    assert roles() == ["member"]


def test_abandoning_the_second_application_leaves_the_first_saved(client):
    """Half a signup is still a saved account and a request the admin can decide."""
    start(client, RABBI_SIGNUP, also=["charity_owner"])
    client.post("/accounts/rabbi-application/", RABBI_FORM)

    assert ApprovalRequest.objects.filter(submitted_by__username="dlevi").count() == 1
    # The claim is not lost: the apply page offers it again, and no role was granted.
    assert roles() == []
    assert client.get("/accounts/owner-application/").status_code == 200


# --- where the half-finished step is reported (D-101, D-100) ----------------


def test_the_apply_page_carries_the_half_finished_signup(client):
    """One page per job: pending reports the decision, apply says what is left to do."""
    start(client, RABBI_SIGNUP, also=["charity_owner"])
    client.post("/accounts/rabbi-application/", RABBI_FORM)

    page = client.get("/accounts/apply/").content.decode()

    assert 'href="/accounts/owner-application/"' in page
    assert "still to fill in" in page


def test_the_pending_page_reports_the_state_and_nothing_else(client):
    start(client, RABBI_SIGNUP, also=["charity_owner"])
    client.post("/accounts/rabbi-application/", RABBI_FORM)

    page = client.get("/accounts/pending/").content.decode()

    assert "still to fill in" not in page
    assert "pending" in page.lower()
