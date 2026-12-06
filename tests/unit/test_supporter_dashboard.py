"""The technical supporter's read-only help-ticket page (§6.3.4, SRS 2.4, D-089)."""

import pytest
from django.urls import reverse

from apps.accounts.models import RoleAssignment
from apps.support.models import Ticket
from tests.factories import RoleAssignmentFactory, UserFactory

pytestmark = pytest.mark.django_db

URL = reverse("dashboards:technical_supporter")


def supporter():
    return RoleAssignmentFactory(role=RoleAssignment.Role.TECHNICAL_SUPPORTER).user


def ticket(**fields):
    fields.setdefault("kind", Ticket.Kind.HELP)
    fields.setdefault("body", "The page will not load.")
    fields.setdefault("email", "asker@example.org")
    return Ticket.objects.create(**fields)


def test_a_supporter_sees_the_page_with_help_requests_only(client):
    supporter_user = supporter()
    ticket(body="Only a help request")
    ticket(kind=Ticket.Kind.REPORT, body="A report about a charity")
    client.force_login(supporter_user)

    html = client.get(URL).content.decode()

    assert "Only a help request" in html
    assert "A report about a charity" not in html


def test_an_admin_may_open_it_and_everyone_else_gets_a_404(client):
    assert client.get(URL).status_code == 404
    for user in (UserFactory(), RoleAssignmentFactory(role=RoleAssignment.Role.MEMBER).user):
        client.force_login(user)
        assert client.get(URL).status_code == 404
    client.force_login(UserFactory(is_superuser=True))
    assert client.get(URL).status_code == 200


def test_a_supporter_replies_and_the_ticket_is_answered(client):
    supporter_user = supporter()
    row = ticket()
    client.force_login(supporter_user)

    response = client.post(URL, {"ticket_id": row.id, "action": "respond", "text": "Try again."})

    assert response.status_code == 302
    row.refresh_from_db()
    assert (row.status, row.response, row.responded_by_id) == (
        Ticket.Status.RESPONDED,
        "Try again.",
        supporter_user.id,
    )


def test_an_empty_reply_is_refused(client):
    client.force_login(supporter())
    row = ticket()

    response = client.post(URL, {"ticket_id": row.id, "action": "respond", "text": ""})

    assert response.status_code == 200
    row.refresh_from_db()
    assert row.status == Ticket.Status.NOT_RESPONDED


def test_asking_to_view_logs_records_the_request_and_shows_no_logs(client):
    client.force_login(supporter())
    row = ticket(body="Private account detail")

    response = client.post(URL, {"ticket_id": row.id, "action": "logs"})

    html = response.content.decode()
    assert "was recorded" in html
    assert "Private account detail" in html  # The ticket itself, never a log line.


def test_asking_for_an_unknown_ticket_is_a_404(client):
    client.force_login(supporter())
    assert client.post(URL, {"ticket_id": 999999, "action": "logs"}).status_code == 404
