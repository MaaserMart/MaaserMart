"""Editing a charity: an owner asks, an admin approves each change (D-YOSEF-charity-edit)."""

import threading
import time
from unittest import mock
from uuid import uuid4

import pytest
from django import db
from django.core import mail

from apps.approvals import services as approvals
from apps.approvals.models import ApprovalRequest, EditRequest
from apps.charities.models import Charity, Link
from apps.charities.services import apply_charity_edit, can_edit, edit_values
from apps.events.models import Event
from tests.factories import UserFactory
from tests.factories.accounts import CharityOwnerFactory, RoleAssignmentFactory
from tests.factories.charities import CharityFactory, LinkFactory

pytestmark = pytest.mark.django_db

ABOUT = "https://aish.example.org/about"


def owner_of(charity):
    user = RoleAssignmentFactory(role="member").user
    RoleAssignmentFactory(user=user, role="charity_owner")
    CharityOwnerFactory(user=user, charity=charity)
    return user


def admin():
    return UserFactory(is_superuser=True, is_staff=True)


def aish():
    charity = CharityFactory(name="Aish", tagline="Old tagline", description="About Aish")
    LinkFactory(charity=charity, kind="website_about", url=ABOUT)
    return charity


def edit_url(charity):
    return f"/charity/{charity.pk}/edit/"


def form(charity, **changes):
    values = edit_values(charity.pk)
    values.update(changes)
    return values


def edits(charity):
    return EditRequest.objects.filter(charity=charity).select_related("approval_request")


# --- charities.services ---------------------------------------------------------


def test_only_owners_of_that_charity_and_admins_can_edit():
    charity, other = aish(), CharityFactory()
    owner = owner_of(charity)
    assert can_edit(owner, charity.pk) is True
    assert can_edit(admin(), charity.pk) is True
    # Near misses: an owner of another charity, a plain member.
    assert can_edit(owner_of(other), charity.pk) is False
    assert can_edit(RoleAssignmentFactory(role="member").user, charity.pk) is False


def test_a_hidden_charity_cannot_be_edited_even_by_its_owner():
    charity = CharityFactory(is_visible=False)
    assert can_edit(owner_of(charity), charity.pk) is False
    assert edit_values(charity.pk) is None


def test_applying_a_link_edit_changes_adds_and_removes_links():
    charity = aish()
    apply_charity_edit(charity.pk, "website_about", "https://aish.example.org/new")
    apply_charity_edit(charity.pk, "website_donate", "https://aish.example.org/give")
    assert dict(Link.objects.filter(charity=charity).values_list("kind", "url")) == {
        "website_about": "https://aish.example.org/new",
        "website_donate": "https://aish.example.org/give",
    }
    apply_charity_edit(charity.pk, "website_donate", "")
    assert not Link.objects.filter(charity=charity, kind="website_donate").exists()
    assert Event.objects.filter(charity=charity, action="charity_updated").count() == 3


def test_applying_a_cleared_tagline_stores_null():
    charity = aish()
    apply_charity_edit(charity.pk, "tagline", "")
    assert Charity.objects.get(pk=charity.pk).tagline is None


def test_an_unknown_field_is_refused():
    with pytest.raises(ValueError):
        apply_charity_edit(aish().pk, "is_visible", "true")


# --- approvals.submit_edit and decide ------------------------------------------------


def test_each_changed_field_is_its_own_pending_request_in_one_batch():
    charity = aish()
    owner = owner_of(charity)
    approvals.submit_edit(
        owner, charity.pk, {"tagline": ("Old tagline", "New"), "website_about": (ABOUT, "")}
    )
    rows = list(edits(charity).order_by("field"))
    assert [(e.field, e.old_value, e.new_value) for e in rows] == [
        ("tagline", "Old tagline", "New"),
        ("website_about", ABOUT, ""),
    ]
    assert {e.approval_request.status for e in rows} == {"pending"}
    assert len({e.approval_request.batch_id for e in rows}) == 1
    assert Charity.objects.get(pk=charity.pk).tagline == "Old tagline"


def test_a_non_owner_cannot_submit_through_the_service_either():
    charity = aish()
    with pytest.raises(PermissionError):
        approvals.submit_edit(owner_of(CharityFactory()), charity.pk, {"name": ("Aish", "X")})
    assert not EditRequest.objects.exists()


def test_an_admins_edit_is_applied_at_once():
    charity = aish()
    approvals.submit_edit(admin(), charity.pk, {"name": ("Aish", "Aish HaTorah")})
    assert Charity.objects.get(pk=charity.pk).name == "Aish HaTorah"
    assert edits(charity).get().approval_request.status == "approved"


def test_approving_applies_the_change_and_emails_the_owner(django_capture_on_commit_callbacks):
    charity = aish()
    owner = owner_of(charity)
    approvals.submit_edit(owner, charity.pk, {"tagline": ("Old tagline", "New tagline")})
    request = edits(charity).get().approval_request
    with django_capture_on_commit_callbacks(execute=True):
        outcome = approvals.decide_request(request.pk, True, admin())
    assert outcome is approvals.DecideOutcome.DONE
    assert Charity.objects.get(pk=charity.pk).tagline == "New tagline"
    assert [m.to for m in mail.outbox] == [[owner.email]]
    assert "tagline of Aish" in mail.outbox[0].body


def test_rejecting_leaves_the_charity_alone(django_capture_on_commit_callbacks):
    charity = aish()
    owner = owner_of(charity)
    approvals.submit_edit(owner, charity.pk, {"tagline": ("Old tagline", "New tagline")})
    with django_capture_on_commit_callbacks(execute=True):
        approvals.decide_request(edits(charity).get().approval_request.pk, False, admin())
    assert Charity.objects.get(pk=charity.pk).tagline == "Old tagline"
    assert "wasn't approved" in mail.outbox[0].body


def test_the_newest_edit_to_a_field_replaces_the_waiting_one():
    charity = aish()
    owner = owner_of(charity)
    approvals.submit_edit(owner, charity.pk, {"tagline": ("Old tagline", "First try")})
    approvals.submit_edit(owner, charity.pk, {"tagline": ("Old tagline", "Second try")})
    first, second = edits(charity).order_by("approval_request__submitted_at", "id")
    assert (first.new_value, first.approval_request.status) == ("First try", "rejected")
    assert first.approval_request.decided_by is None
    assert (second.new_value, second.approval_request.status) == ("Second try", "pending")
    # The replaced one is gone from the queue and can't be approved later.
    queued = [i.detail for i in approvals.get_requests() if i.kind == "edit"]
    assert len(queued) == 1 and "Second try" in queued[0]
    outcome = approvals.decide_request(first.approval_request.pk, True, admin())
    assert outcome is approvals.DecideOutcome.ALREADY_DECIDED
    assert Charity.objects.get(pk=charity.pk).tagline == "Old tagline"


def test_an_admins_edit_closes_a_waiting_owner_edit_so_it_cannot_overwrite_later():
    charity = aish()
    approvals.submit_edit(owner_of(charity), charity.pk, {"tagline": ("Old tagline", "Owner's")})
    stale = edits(charity).get().approval_request
    approvals.submit_edit(admin(), charity.pk, {"tagline": ("Old tagline", "Admin's")})
    outcome = approvals.decide_request(stale.pk, True, admin())
    assert outcome is approvals.DecideOutcome.ALREADY_DECIDED
    assert Charity.objects.get(pk=charity.pk).tagline == "Admin's"


@pytest.mark.parametrize("replacer", ["owner", "admin"])
def test_someone_else_replacing_an_edit_emails_its_sender(
    replacer, django_capture_on_commit_callbacks
):
    charity = aish()
    first = owner_of(charity)
    second = owner_of(charity) if replacer == "owner" else admin()
    approvals.submit_edit(first, charity.pk, {"tagline": ("Old tagline", "First try")})
    with django_capture_on_commit_callbacks(execute=True):
        approvals.submit_edit(second, charity.pk, {"tagline": ("Old tagline", "Second try")})
    assert [m.to for m in mail.outbox] == [[first.email]]
    assert "tagline of Aish was replaced by a newer change" in mail.outbox[0].body


def test_replacing_your_own_edit_or_another_field_emails_nobody(
    django_capture_on_commit_callbacks,
):
    charity = aish()
    first, second = owner_of(charity), owner_of(charity)
    with django_capture_on_commit_callbacks(execute=True):
        approvals.submit_edit(first, charity.pk, {"tagline": ("Old tagline", "First try")})
        approvals.submit_edit(first, charity.pk, {"tagline": ("Old tagline", "Second try")})
        approvals.submit_edit(second, charity.pk, {"name": ("Aish", "Aish HaTorah")})
    assert mail.outbox == []


@pytest.mark.django_db(transaction=True)
def test_two_edits_to_a_field_at_the_same_moment_leave_only_one_waiting():
    """Real threads, each with its own database connection."""
    charity = aish()
    owners = [owner_of(charity), owner_of(charity)]
    barrier = threading.Barrier(2)
    real_name = approvals.charities.get_charity_name
    errors = []

    def slow_name(charity_id):
        time.sleep(0.3)  # widen the gap between closing the old edit and saving the new one
        return real_name(charity_id)

    def send(owner, value):
        try:
            barrier.wait()
            approvals.submit_edit(owner, charity.pk, {"tagline": ("Old tagline", value)})
        except Exception as error:
            errors.append(error)
        finally:
            db.connection.close()

    with mock.patch.object(approvals.charities, "get_charity_name", slow_name):
        threads = [
            threading.Thread(target=send, args=(owner, f"From {i}"))
            for i, owner in enumerate(owners)
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
    assert errors == []
    statuses = [e.approval_request.status for e in edits(charity)]
    assert sorted(statuses) == ["pending", "rejected"]
    # The one replaced is the one whose sender is told.
    replaced = edits(charity).get(approval_request__status="rejected").approval_request
    assert [m.to for m in mail.outbox] == [[replaced.submitted_by.email]]


def test_an_edit_to_another_field_or_charity_is_not_replaced():
    charity, other = aish(), aish()
    owner = owner_of(charity)
    approvals.submit_edit(owner, charity.pk, {"tagline": ("Old tagline", "Kept")})
    approvals.submit_edit(owner_of(other), other.pk, {"tagline": ("Old tagline", "Other")})
    approvals.submit_edit(owner, charity.pk, {"name": ("Aish", "Aish HaTorah")})
    assert set(
        EditRequest.objects.filter(approval_request__status="pending").values_list(
            "new_value", flat=True
        )
    ) == {"Kept", "Other", "Aish HaTorah"}


def test_the_queue_shows_the_change():
    charity = aish()
    approvals.submit_edit(owner_of(charity), charity.pk, {"tagline": ("Old tagline", "New")})
    item = next(i for i in approvals.get_requests() if i.kind == "edit")
    assert item.detail == f"Aish (#{charity.pk}): tagline “Old tagline” → “New”"
    assert item.decidable is True


def test_a_profile_edit_is_not_decidable_here():
    """Nothing files these yet; the queue must not apply one to a charity."""
    user = UserFactory()
    request = ApprovalRequest.objects.create(submitted_by=user, kind="edit", batch_id=uuid4())
    EditRequest.objects.create(
        approval_request=request, user=user, target_type="profile", field="title", new_value="Rav"
    )
    assert (
        approvals.decide_request(request.pk, True, admin()) is approvals.DecideOutcome.NOT_DECIDABLE
    )


# --- /charity/<id>/edit/ -------------------------------------------------------------


def test_the_owner_sees_the_button_and_a_filled_in_form(client):
    charity = aish()
    client.force_login(owner_of(charity))
    assert edit_url(charity) in client.get(f"/charity/{charity.pk}/").content.decode()
    page = client.get(edit_url(charity)).content.decode()
    assert 'value="Old tagline"' in page and f'value="{ABOUT}"' in page


def test_others_see_no_button(client):
    charity = aish()
    client.force_login(owner_of(CharityFactory()))
    assert edit_url(charity) not in client.get(f"/charity/{charity.pk}/").content.decode()


def test_swapping_the_id_gives_404(client):
    """An owner who types another charity's id sees nothing; their own works."""
    mine, theirs = aish(), CharityFactory()
    client.force_login(owner_of(mine))
    assert client.get(edit_url(mine)).status_code == 200
    assert client.get(edit_url(theirs)).status_code == 404
    assert client.post(edit_url(theirs), form(theirs, name="Mine now")).status_code == 404
    assert client.get("/charity/999999/edit/").status_code == 404
    assert not EditRequest.objects.exists()


def test_a_member_gets_404_and_a_visitor_is_sent_to_log_in(client):
    charity = aish()
    response = client.get(edit_url(charity))
    assert response.status_code == 302 and "/accounts/login/" in response.url
    client.force_login(RoleAssignmentFactory(role="member").user)
    assert client.get(edit_url(charity)).status_code == 404


def test_sending_changes_files_only_the_changed_fields(client):
    charity = aish()
    client.force_login(owner_of(charity))
    response = client.post(
        edit_url(charity), form(charity, tagline="New tagline", website_about="")
    )
    assert response.url == f"/charity/{charity.pk}/edit/sent/"
    assert sorted(edits(charity).values_list("field", flat=True)) == ["tagline", "website_about"]
    assert "Aish" in client.get(response.url).content.decode()


def test_sending_nothing_changed_says_so(client):
    charity = aish()
    client.force_login(owner_of(charity))
    response = client.post(edit_url(charity), form(charity))
    assert response.status_code == 400
    assert "change anything" in response.content.decode()
    assert not EditRequest.objects.exists()


def test_an_admin_edit_lands_on_the_charity_page_already_changed(client):
    charity = aish()
    client.force_login(admin())
    response = client.post(edit_url(charity), form(charity, name="Aish HaTorah"))
    assert response.url == f"/charity/{charity.pk}/"
    assert "Aish HaTorah" in client.get(response.url).content.decode()


def test_the_owner_dashboard_links_to_edit(client):
    charity = aish()
    client.force_login(owner_of(charity))
    assert edit_url(charity) in client.get("/dashboard/owner/").content.decode()


@pytest.mark.parametrize("is_admin", [True, False])
def test_the_pages_only_promise_a_review_when_there_will_be_one(client, is_admin):
    charity = aish()
    user = admin() if is_admin else owner_of(charity)
    client.force_login(user)

    for url in (edit_url(charity), "/charity/add/"):
        page = client.get(url).content.decode()
        assert ("An admin checks" in page) is not is_admin
        assert ("You are an admin" in page) is is_admin
