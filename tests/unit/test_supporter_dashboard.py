"""The technical supporter's pages and the submitter's consent (§6.3.4, SRS 2.4, D-089, D-090)."""

import pytest
from django.urls import reverse

from apps.accounts.models import RoleAssignment
from apps.support.models import LogConsent, Ticket
from tests.factories import RoleAssignmentFactory, UserFactory

pytestmark = pytest.mark.django_db

URL = reverse("dashboards:technical_supporter")


def supporter():
    return RoleAssignmentFactory(role=RoleAssignment.Role.TECHNICAL_SUPPORTER).user


def ticket(body="The page will not load.", approved=None, **fields):
    """A help ticket, with the submitter's answer when `approved` is given."""
    fields.setdefault("kind", Ticket.Kind.HELP)
    fields.setdefault("email", "asker@example.org")
    row = Ticket.objects.create(body=body, **fields)
    if approved is not None:
        LogConsent.objects.create(ticket=row, approved=approved)
    return row


def logs_url(row):
    return reverse("dashboards:supporter_logs", args=[row.id])


# --- what the page shows ----------------------------------------------------


def test_a_supporter_sees_the_page_with_help_requests_only(client):
    client.force_login(supporter())
    ticket(body="Only a help request", approved=True)
    ticket(kind=Ticket.Kind.REPORT, body="A report about a charity")

    html = client.get(URL).content.decode()

    assert "Only a help request" in html
    assert "A report about a charity" not in html


def test_an_unapproved_ticket_is_listed_without_its_text_or_reply(client):
    client.force_login(supporter())
    row = ticket(body="Private account detail", approved=False)

    html = client.get(URL).content.decode()

    assert f"Ticket {row.id}" in html
    assert "Private account detail" not in html
    assert "Send reply" not in html
    assert "did not approve log access" in html


def test_an_approved_ticket_shows_its_text_and_the_record_link(client):
    client.force_login(supporter())
    row = ticket(body="The page will not load.", approved=True)

    html = client.get(URL).content.decode()

    assert "The page will not load." in html
    assert logs_url(row) in html
    assert "approved log access" in html


def test_an_admin_may_open_it_and_everyone_else_gets_a_404(client):
    assert client.get(URL).status_code == 404
    for user in (UserFactory(), RoleAssignmentFactory(role=RoleAssignment.Role.MEMBER).user):
        client.force_login(user)
        assert client.get(URL).status_code == 404
    client.force_login(UserFactory(is_superuser=True))
    assert client.get(URL).status_code == 200


def test_an_admin_sees_an_unapproved_ticket_and_its_record(client):
    """An admin may do everything (SRS 2.4), consent or not."""
    row = ticket(body="Private account detail", approved=False)
    admin_user = UserFactory(is_superuser=True, is_staff=True)
    client.force_login(admin_user)

    assert "Private account detail" in client.get(URL).content.decode()
    assert "Private account detail" in client.get(logs_url(row)).content.decode()


# --- replying ---------------------------------------------------------------


def test_a_supporter_replies_to_an_approved_ticket_and_it_is_answered(client):
    supporter_user = supporter()
    row = ticket(approved=True)
    client.force_login(supporter_user)

    response = client.post(URL, {"ticket_id": row.id, "action": "respond", "text": "Try again."})

    assert response.status_code == 302
    row.refresh_from_db()
    assert (row.status, row.response, row.responded_by_id) == (
        Ticket.Status.RESPONDED,
        "Try again.",
        supporter_user.id,
    )


def test_replying_to_an_unapproved_ticket_is_a_404(client):
    client.force_login(supporter())
    row = ticket(approved=False)

    response = client.post(URL, {"ticket_id": row.id, "action": "respond", "text": "Try again."})

    assert response.status_code == 404
    row.refresh_from_db()
    assert row.status == Ticket.Status.NOT_RESPONDED


def test_replying_to_a_report_is_a_404(client):
    """A report has no consent row: it is the admins' to judge."""
    client.force_login(supporter())
    row = ticket(kind=Ticket.Kind.REPORT, body="A report")

    assert client.post(URL, {"ticket_id": row.id, "text": "x"}).status_code == 404


def test_an_empty_reply_is_refused(client):
    client.force_login(supporter())
    row = ticket(approved=True)

    response = client.post(URL, {"ticket_id": row.id, "action": "respond", "text": ""})

    assert response.status_code == 200
    row.refresh_from_db()
    assert row.status == Ticket.Status.NOT_RESPONDED


# --- the record page --------------------------------------------------------


def test_the_record_page_shows_what_the_submitter_approved(client):
    client.force_login(supporter())
    row = ticket(body="It says my maaser is wrong.", approved=True)

    response = client.get(logs_url(row))

    html = response.content.decode()
    assert response.status_code == 200
    assert "It says my maaser is wrong." in html
    assert "approved log access" in html


def test_the_record_page_is_a_404_without_approval(client):
    client.force_login(supporter())
    row = ticket(approved=False)

    assert client.get(logs_url(row)).status_code == 404


def test_the_record_page_is_a_404_for_an_unknown_or_reported_ticket(client):
    client.force_login(supporter())
    report = ticket(kind=Ticket.Kind.REPORT, body="A report")

    assert client.get(reverse("dashboards:supporter_logs", args=[999999])).status_code == 404
    assert client.get(logs_url(report)).status_code == 404


def test_the_record_page_is_a_404_for_anyone_without_the_role(client):
    row = ticket(approved=True)
    client.force_login(RoleAssignmentFactory(role=RoleAssignment.Role.MEMBER).user)

    assert client.get(logs_url(row)).status_code == 404
