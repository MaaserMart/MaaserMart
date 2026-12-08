"""Adding a charity: anyone asks, an admin approves (§6.2.14, D-YOSEF-charity-addition)."""

from uuid import uuid4

import pytest
from django.core import mail

from apps.accounts.models import CharityOwner, RoleAssignment
from apps.approvals import services as approvals
from apps.approvals.models import ApprovalRequest, NewCharityRequest, OwnerClaimRequest
from apps.charities.models import Charity, Link
from apps.charities.services import create_charity, find_similar_charities
from tests.factories import UserFactory
from tests.factories.accounts import RoleAssignmentFactory
from tests.factories.charities import CharityFactory, LinkFactory

pytestmark = pytest.mark.django_db

ADD = "/charity/add/"
SENT = "/charity/add/sent/"
DONATE = "https://tomchei.example.org/donate"


def member():
    return RoleAssignmentFactory(role=RoleAssignment.Role.MEMBER).user


def admin():
    return UserFactory(is_superuser=True, is_staff=True)


def charity_request(charity):
    return NewCharityRequest.objects.get(charity=charity)


def request_for(charity):
    return NewCharityRequest.objects.get(charity=charity).approval_request


def submit(user, name="Tomchei Shabbos", **kwargs):
    result = approvals.submit_new_charity(user, name, **kwargs)
    return Charity.objects.get(pk=result.charity_id), result


# --- charities.services.create_charity ---------------------------------------


def test_a_created_charity_is_hidden_with_its_links():
    charity_id = create_charity(
        " Tomchei Shabbos ", "Food for Shabbos", "", {"website_donate": DONATE, "website_about": ""}
    )
    charity = Charity.objects.get(pk=charity_id)
    assert (charity.name, charity.tagline, charity.description) == (
        "Tomchei Shabbos",
        "Food for Shabbos",
        None,
    )
    assert charity.is_visible is False
    assert list(Link.objects.filter(charity=charity).values_list("kind", "url")) == [
        ("website_donate", DONATE)
    ]


def test_a_charity_needs_a_name():
    with pytest.raises(ValueError):
        create_charity("   ")
    assert not Charity.objects.exists()


def test_an_unknown_link_kind_is_refused():
    with pytest.raises(ValueError):
        create_charity("Tomchei Shabbos", links={"website_twitter": DONATE})


# --- charities.services.find_similar_charities --------------------------------


def test_the_same_name_in_other_capitals_is_similar():
    charity = CharityFactory(name="Tomchei Shabbos")
    assert [c.id for c in find_similar_charities("  tomchei SHABBOS ")] == [charity.id]


def test_a_misspelled_name_with_the_same_website_is_similar():
    charity = CharityFactory(name="Tomchei Shabbos")
    LinkFactory(charity=charity, kind="website_donate", url="https://www.tomchei.example.org/")
    found = find_similar_charities("Tomchai Shabos", ["http://tomchei.example.org"])
    assert [c.id for c in found] == [charity.id]


def test_a_different_name_and_website_is_not_similar():
    charity = CharityFactory(name="Tomchei Shabbos")
    LinkFactory(charity=charity, kind="website_donate", url="https://tomchei.example.org/")
    # Near miss: the URL contains the other one but isn't the same site.
    assert find_similar_charities("Hatzolah", ["https://tomchei.example.org/donate"]) == ()


def test_a_hidden_charity_is_never_shown_as_similar():
    CharityFactory(name="Tomchei Shabbos", is_visible=False)
    assert find_similar_charities("Tomchei Shabbos") == ()


# --- approvals.submit_new_charity -----------------------------------------------


def test_a_members_request_waits_hidden_for_an_admin():
    user = member()
    charity, result = submit(user, links={"website_donate": DONATE})
    assert result.outcome is approvals.SubmitOutcome.SUBMITTED
    assert result.published is False
    assert charity.is_visible is False
    request = request_for(charity)
    assert (request.kind, request.status, request.submitted_by) == ("new_charity", "pending", user)
    assert request.batch_id is not None


def test_a_visitors_request_has_no_account():
    from django.contrib.auth.models import AnonymousUser

    charity, _ = submit(AnonymousUser(), contact_email=" visitor@example.com ")
    assert request_for(charity).submitted_by is None
    assert charity_request(charity).contact_email == "visitor@example.com"


def test_a_visitor_without_an_email_is_refused():
    from django.contrib.auth.models import AnonymousUser

    with pytest.raises(ValueError):
        approvals.submit_new_charity(AnonymousUser(), "Tomchei Shabbos", contact_email="  ")
    assert not Charity.objects.exists()


def test_a_logged_in_request_stores_no_contact_email():
    charity, _ = submit(member(), contact_email="someone@example.com")
    assert charity_request(charity).contact_email is None


def test_an_admins_request_is_approved_and_published_at_once():
    boss = admin()
    charity, result = submit(boss)
    assert result.published is True
    assert charity.is_visible is True
    request = request_for(charity)
    assert (request.status, request.decided_by) == ("approved", boss)


def test_asking_to_own_it_files_a_claim_in_the_same_batch():
    user = member()
    charity, _ = submit(user, claim=True)
    new = request_for(charity)
    claim = OwnerClaimRequest.objects.get(charity=charity).approval_request
    assert (claim.kind, claim.status, claim.submitted_by) == ("owner_claim", "pending", user)
    assert claim.batch_id == new.batch_id
    assert approvals.latest_application(user) == ("charity owner", "pending")


def test_someone_already_claiming_cannot_claim_through_a_new_charity():
    """One owner application at a time; a rabbi application is a different role (D-100)."""
    user = member()
    approvals.submit_owner_claim(user, CharityFactory().pk)
    result = approvals.submit_new_charity(user, "Tomchei Shabbos", claim=True)
    assert result.outcome is approvals.SubmitOutcome.ALREADY_APPLIED
    assert not Charity.objects.filter(name="Tomchei Shabbos").exists()


def test_a_charity_request_is_not_an_application():
    """Asking for charities never uses up the one role application."""
    user = member()
    submit(user)
    submit(user, name="Hatzolah")
    assert approvals.latest_application(user) is None
    assert approvals.can_apply(user) is True
    outcome = approvals.submit_rabbi_request(user, "Moshe Cohen", "Rav")
    assert outcome is approvals.SubmitOutcome.SUBMITTED


# --- approvals.decide_request ---------------------------------------------------


def test_approving_publishes_it_and_emails_the_member(django_capture_on_commit_callbacks):
    user = member()
    charity, _ = submit(user)
    with django_capture_on_commit_callbacks(execute=True):
        outcome = approvals.decide_request(request_for(charity).pk, True, admin())
    assert outcome is approvals.DecideOutcome.DONE
    charity.refresh_from_db()
    assert charity.is_visible is True
    assert [m.to for m in mail.outbox] == [[user.email]]
    assert "Tomchei Shabbos" in mail.outbox[0].subject
    # Approving a charity grants no role.
    assert not RoleAssignment.objects.filter(user=user).exclude(role="member").exists()


def test_rejecting_keeps_it_hidden_and_says_so(django_capture_on_commit_callbacks):
    user = member()
    charity, _ = submit(user)
    with django_capture_on_commit_callbacks(execute=True):
        approvals.decide_request(request_for(charity).pk, False, admin())
    charity.refresh_from_db()
    assert charity.is_visible is False
    assert request_for(charity).status == "rejected"
    assert "wasn't approved" in mail.outbox[0].body


def test_rejecting_a_charity_rejects_the_claim_sent_with_it_in_one_email(
    django_capture_on_commit_callbacks,
):
    user, decider = member(), admin()
    charity, _ = submit(user, claim=True)
    other, _ = submit(member(), name="Other", claim=True)
    with django_capture_on_commit_callbacks(execute=True):
        approvals.decide_request(request_for(charity).pk, False, decider)
    claim = OwnerClaimRequest.objects.get(charity=charity).approval_request
    assert (claim.status, claim.decided_by) == ("rejected", decider)
    assert claim.decided_at is not None
    # Somebody else's claim is untouched.
    assert OwnerClaimRequest.objects.get(charity=other).approval_request.status == "pending"
    assert [m.to for m in mail.outbox] == [[user.email]]
    assert "request to be its owner was closed" in mail.outbox[0].body


def test_the_admin_is_told_the_claim_was_rejected_too(client):
    charity, _ = submit(member(), claim=True)
    plain, _ = submit(member(), name="Plain")
    client.force_login(admin())
    for target, told in [(charity, True), (plain, False)]:
        url = f"/admin/approvals/{request_for(target).pk}/decide/"
        page = client.post(url, {"decision": "reject"}, follow=True).content.decode()
        assert "Rejected." in page
        assert ("request to own this charity was rejected with it" in page) is told


def test_a_rejection_without_a_waiting_claim_does_not_mention_one(
    django_capture_on_commit_callbacks,
):
    charity, _ = submit(member(), claim=True)
    claim = OwnerClaimRequest.objects.get(charity=charity).approval_request
    first, second = admin(), admin()
    approvals.decide_request(claim.pk, False, first)
    with django_capture_on_commit_callbacks(execute=True):
        approvals.decide_request(request_for(charity).pk, False, second)
    claim.refresh_from_db()
    assert claim.decided_by == first
    assert "owner" not in mail.outbox[-1].body


def test_approving_a_charity_leaves_its_claim_waiting():
    charity, _ = submit(member(), claim=True)
    approvals.decide_request(request_for(charity).pk, True, admin())
    assert OwnerClaimRequest.objects.get(charity=charity).approval_request.status == "pending"


def test_a_visitor_is_emailed_at_the_address_they_gave(django_capture_on_commit_callbacks):
    from django.contrib.auth.models import AnonymousUser

    charity, _ = submit(AnonymousUser(), contact_email="visitor@example.com")
    with django_capture_on_commit_callbacks(execute=True):
        outcome = approvals.decide_request(request_for(charity).pk, False, admin())
    assert outcome is approvals.DecideOutcome.DONE
    assert [m.to for m in mail.outbox] == [["visitor@example.com"]]
    assert "wasn't approved" in mail.outbox[0].body


def test_approving_both_makes_the_owner_own_the_new_charity():
    user = member()
    charity, _ = submit(user, claim=True)
    boss = admin()
    approvals.decide_request(request_for(charity).pk, True, boss)
    claim = OwnerClaimRequest.objects.get(charity=charity).approval_request
    approvals.decide_request(claim.pk, True, boss)
    assert CharityOwner.objects.filter(user=user, charity=charity).exists()
    assert Charity.objects.get(pk=charity.pk).is_visible is True


def test_the_queue_groups_one_submission_into_one_batch(client):
    """§7.1.6: the new charity and its claim are shown together, not apart."""
    submit(member(), claim=True)
    batches = approvals.get_batches()

    assert len(batches) == 1
    assert len(batches[0].items) == 2

    client.force_login(admin())
    html = client.get("/admin/approvals/").content.decode()
    assert f"Batch {batches[0].label}" in html
    assert "2 requests" in html


def test_the_queue_shows_which_charity_to_add():
    charity, _ = submit(member())
    item = next(i for i in approvals.get_requests() if i.kind == "new_charity")
    assert item.detail == f"Add Tomchei Shabbos (#{charity.pk})"
    assert item.decidable is True


# --- /charity/add/ ----------------------------------------------------------------


def form(**overrides):
    data = {
        "name": "Tomchei Shabbos",
        "tagline": "",
        "description": "",
        "website_donate": DONATE,
        "contact_email": "visitor@example.com",
    }
    data.update(overrides)
    return data


def test_a_visitor_is_asked_for_an_email_but_not_offered_the_owner_box(client):
    page = client.get(ADD)
    assert page.status_code == 200
    assert 'name="claim"' not in page.content.decode()
    assert 'name="contact_email"' in page.content.decode()


def test_a_member_is_not_asked_for_an_email(client):
    client.force_login(member())
    assert 'name="contact_email"' not in client.get(ADD).content.decode()


def test_a_visitor_must_give_an_email(client):
    response = client.post(ADD, form(contact_email=""))
    assert response.status_code == 400
    assert not Charity.objects.exists()


def test_a_visitor_sends_a_request_and_sees_thanks(client):
    response = client.post(ADD, form())
    assert response.status_code == 302 and response.url == SENT
    charity = Charity.objects.get(name="Tomchei Shabbos")
    assert request_for(charity).submitted_by is None
    page = client.get(SENT).content.decode()
    assert "Tomchei Shabbos" in page
    # The thanks page shows once; a reload goes back to the form.
    assert client.get(SENT).url == ADD


def test_a_name_is_required(client):
    response = client.post(ADD, form(name=""))
    assert response.status_code == 400
    assert not Charity.objects.exists()


def test_a_bad_link_is_refused(client):
    response = client.post(ADD, form(website_donate="not a url"))
    assert response.status_code == 400
    assert not Charity.objects.exists()


def test_a_description_is_bounded(client):
    """A description is a page, not an unbounded row (issue #19, D-093)."""
    response = client.post(ADD, form(description="x" * 5001))
    assert response.status_code == 400
    assert not Charity.objects.exists()


def test_a_look_alike_warns_first_and_can_be_added_anyway(client):
    existing = CharityFactory(name="Tomchei Shabbos")
    warned = client.post(ADD, form(name="TOMCHEI SHABBOS"))
    assert warned.status_code == 200
    page = warned.content.decode()
    assert "Did you mean" in page and f"/charity/{existing.pk}/" in page
    assert Charity.objects.count() == 1
    added = client.post(ADD, form(name="TOMCHEI SHABBOS", add_anyway="1"))
    assert added.status_code == 302
    assert Charity.objects.count() == 2


def test_the_owner_link_ticks_the_box_for_a_member_who_may_apply(client):
    client.force_login(member())
    page = client.get(ADD + "?owner=1").content.decode()
    assert 'name="claim" checked' in page


def test_a_member_who_asks_to_own_it_goes_to_their_application(client):
    user = member()
    client.force_login(user)
    response = client.post(ADD, form(claim="on"))
    assert response.url == "/accounts/pending/"
    assert OwnerClaimRequest.objects.filter(approval_request__submitted_by=user).exists()


def test_a_forged_owner_box_is_ignored_for_someone_already_claiming(client):
    user = member()
    approvals.submit_owner_claim(user, CharityFactory().pk)
    client.force_login(user)
    before = OwnerClaimRequest.objects.count()
    page = client.get(ADD + "?owner=1").content.decode()
    assert 'name="claim"' not in page
    response = client.post(ADD, form(claim="on"))
    assert response.url == SENT
    assert OwnerClaimRequest.objects.count() == before
    assert ApprovalRequest.objects.filter(kind="new_charity", submitted_by=user).exists()


def test_an_admin_lands_on_the_new_published_charity(client):
    client.force_login(admin())
    response = client.post(ADD, form())
    charity = Charity.objects.get(name="Tomchei Shabbos")
    assert response.url == f"/charity/{charity.pk}/"
    assert client.get(response.url).status_code == 200


# --- Only approved charities are shown (D-042's flip) -----------------------------


def test_a_requested_charity_is_not_listed_until_approved(client):
    client.post(ADD, form())
    charity = Charity.objects.get(name="Tomchei Shabbos")
    assert "Tomchei Shabbos" not in client.get("/charity/").content.decode()
    approvals.decide_request(request_for(charity).pk, True, admin())
    assert "Tomchei Shabbos" in client.get("/charity/").content.decode()


def test_a_hidden_charitys_page_is_404_by_id(client):
    """Swap test: typing a pending charity's id shows nothing, even to whoever asked."""
    user = member()
    hidden, _ = submit(user)
    shown = CharityFactory()
    client.force_login(user)
    assert client.get(f"/charity/{shown.pk}/").status_code == 200
    assert client.get(f"/charity/{hidden.pk}/").status_code == 404


def test_the_queue_does_not_call_a_visitor_a_deleted_account(client):
    from django.contrib.auth.models import AnonymousUser

    submit(AnonymousUser(), contact_email="visitor@example.com")
    client.force_login(admin())
    page = client.get("/admin/approvals/").content.decode()
    assert "a visitor<br>" in page and "mailto:visitor@example.com" in page


# --- Review fixes: a hidden charity stays private (D-YOSEF-published-only) ------------


def test_a_link_on_a_hidden_charity_cannot_be_followed(client):
    """C3: hiding a charity stops its outbound links, not just its page."""
    hidden = CharityFactory(is_visible=False)
    link = LinkFactory(charity=hidden)

    assert client.get(f"/charity/{hidden.pk}/link/{link.pk}/").status_code == 404


def test_the_link_redirect_is_get_only(client):
    """C6: a click is a write, and a redirect is not a form target."""
    charity = CharityFactory()
    link = LinkFactory(charity=charity)
    url = f"/charity/{charity.pk}/link/{link.pk}/"

    assert client.post(url).status_code == 405
    assert client.get(url).status_code == 302


def test_the_report_form_does_not_name_a_hidden_charity_by_id(client):
    hidden = CharityFactory(name="Secret Pending Charity", is_visible=False)
    page = client.get(f"/support/report/?charity={hidden.pk}").content.decode()
    assert "Secret Pending Charity" not in page


def test_nobody_can_claim_a_hidden_charity_by_id():
    hidden = CharityFactory(is_visible=False)
    outcome = approvals.submit_owner_claim(member(), hidden.pk)
    assert outcome is approvals.SubmitOutcome.NO_SUCH_CHARITY
    assert not OwnerClaimRequest.objects.exists()


def test_a_claim_cannot_be_approved_before_its_charity():
    user = member()
    charity, _ = submit(user, claim=True)
    claim = OwnerClaimRequest.objects.get(charity=charity).approval_request
    outcome = approvals.decide_request(claim.pk, True, admin())
    assert outcome is approvals.DecideOutcome.CHARITY_NOT_APPROVED
    claim.refresh_from_db()
    assert claim.status == "pending"
    assert not CharityOwner.objects.filter(user=user).exists()


def test_approving_a_claim_whose_details_are_missing_changes_nothing():
    claim = ApprovalRequest.objects.create(
        submitted_by=member(), kind="owner_claim", batch_id=uuid4()
    )
    outcome = approvals.decide_request(claim.pk, True, admin())
    assert outcome is approvals.DecideOutcome.NOT_DECIDABLE
    claim.refresh_from_db()
    assert claim.status == "pending"


def test_a_claim_on_a_hidden_charity_can_still_be_rejected():
    charity, _ = submit(member(), claim=True)
    claim = OwnerClaimRequest.objects.get(charity=charity).approval_request
    assert approvals.decide_request(claim.pk, False, admin()) is approvals.DecideOutcome.DONE


def test_a_rabbi_cannot_open_or_write_a_haskama_on_a_hidden_charity(client):
    from apps.charities.services import HaskamaOutcome, save_haskama

    rabbi = RoleAssignmentFactory(role=RoleAssignment.Role.RABBI).user
    hidden = CharityFactory(is_visible=False)
    client.force_login(rabbi)
    assert client.get(f"/dashboard/rabbi/haskama/{hidden.pk}/").status_code == 404
    assert save_haskama(rabbi.pk, hidden.pk, "approve") is HaskamaOutcome.NO_SUCH_CHARITY


def test_a_haskama_written_before_the_charity_was_hidden_cannot_be_opened(client):
    from tests.factories.charities import HaskamaFactory

    haskama = HaskamaFactory(rabbi_user=RoleAssignmentFactory(role=RoleAssignment.Role.RABBI).user)
    Charity.objects.filter(pk=haskama.charity_id).update(is_visible=False)
    client.force_login(haskama.rabbi_user)
    assert client.get(f"/dashboard/rabbi/haskama/{haskama.charity_id}/").status_code == 404


@pytest.mark.parametrize("name", ["Evil\nBcc: x@example.com", "Tab\there", "Bell\x07"])
def test_a_name_must_be_one_line(client, name):
    response = client.post(ADD, form(name=name))
    assert response.status_code == 400
    assert not Charity.objects.exists()


def test_an_old_multi_line_name_still_gets_its_email(django_capture_on_commit_callbacks):
    user = member()
    charity, _ = submit(user, name="Two\nLines")
    with django_capture_on_commit_callbacks(execute=True):
        approvals.decide_request(request_for(charity).pk, True, admin())
    assert [m.subject for m in mail.outbox] == ["Two Lines is now on MaaserMart"]


# --- Request and report are page buttons, not nav links (D-YOSEF-charity-buttons) ---


def test_the_listing_has_the_request_button_and_the_nav_does_not(client):
    page = client.get("/charity/").content.decode()
    assert (
        f'<a class="filters__apply listing__request" href="{ADD}">Request a charity +</a>' in page
    )
    assert page.count(f'href="{ADD}"') == 1
    assert 'href="/support/report/"' not in page


def test_a_charity_page_has_a_report_this_charity_button(client):
    charity = CharityFactory()
    page = client.get(f"/charity/{charity.pk}/").content.decode()
    assert f'href="/support/report/?charity={charity.pk}">Report this charity</a>' in page
    assert f'href="{ADD}"' not in page
