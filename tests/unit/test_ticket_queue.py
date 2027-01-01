"""The admin ticket queue at /admin/tickets/ (§7.3.10, D-073)."""

import logging
from datetime import timedelta
from unittest import mock

import pytest
from django.core import mail
from django.urls import reverse
from django.utils import timezone

from apps.support.models import Ticket
from apps.support.repositories import STATUS_RANK
from apps.support.services import (
    CLOSE,
    RESPOND,
    TicketError,
    get_tickets,
    resolve_ticket,
)
from tests.factories import CharityFactory, UserFactory
from tests.factories.accounts import DEFAULT_PASSWORD

pytestmark = pytest.mark.django_db

QUEUE = reverse("support_admin:tickets")


def _ticket(**fields):
    fields.setdefault("kind", Ticket.Kind.HELP)
    fields.setdefault("body", "Help me")
    fields.setdefault("email", "asker@example.com")
    return Ticket.objects.create(**fields)


@pytest.fixture
def admin_user():
    # An admin is a superuser since D-YOSEF-admin-superuser; is_staff alone opens
    # /django-admin/ but does not make someone a MaaserMart admin.
    return UserFactory(is_staff=True, is_superuser=True)


@pytest.fixture
def admin_client(client, admin_user):
    client.login(username=admin_user.username, password=DEFAULT_PASSWORD)
    return client


# --- services --------------------------------------------------------------


class TestGetTickets:
    def test_unanswered_first_then_oldest_and_closed_left_out(self):
        old_answered = _ticket(status=Ticket.Status.RESPONDED)
        new_open = _ticket()
        old_open = _ticket()
        _ticket(status=Ticket.Status.CLOSED)
        Ticket.objects.filter(pk=old_open.pk).update(created=timezone.now() - timedelta(days=2))
        Ticket.objects.filter(pk=old_answered.pk).update(created=timezone.now() - timedelta(days=3))
        assert [t.id for t in get_tickets()] == [old_open.id, new_open.id, old_answered.id]

    def test_card_names_the_charity_and_the_guest(self):
        charity = CharityFactory(name="Kupat Ha'ir")
        _ticket(kind=Ticket.Kind.REPORT, charity=charity)
        (card,) = get_tickets()
        assert (card.charity_name, card.from_member) == ("Kupat Ha'ir", False)

    def test_member_ticket(self):
        user = UserFactory()
        _ticket(submitted_by=user)
        assert get_tickets()[0].from_member is True

    def test_every_open_status_has_a_rank(self):
        """A new status must be ranked by hand, not reorder the queue by accident."""
        open_statuses = set(Ticket.Status.values) - {Ticket.Status.CLOSED}
        assert set(STATUS_RANK) == open_statuses


class TestResolveTicket:
    def test_respond_saves_and_emails(self, admin_user, django_capture_on_commit_callbacks):
        ticket = _ticket(body="Where is the calculator?")
        with django_capture_on_commit_callbacks(execute=True):
            resolve_ticket(ticket.id, admin_user.id, "  Under Maaser tools.  ", RESPOND)
        ticket.refresh_from_db()
        assert ticket.status == Ticket.Status.RESPONDED
        assert ticket.response == "Under Maaser tools."
        assert ticket.responded_by_id == admin_user.id
        assert ticket.responded is not None
        (sent,) = mail.outbox
        assert sent.to == ["asker@example.com"]
        assert "Under Maaser tools." in sent.body
        assert "Where is the calculator?" in sent.body

    def test_respond_needs_text(self, admin_user):
        ticket = _ticket()
        with pytest.raises(TicketError):
            resolve_ticket(ticket.id, admin_user.id, " ", RESPOND)
        assert not mail.outbox

    def test_close_without_text_sends_nothing(self, admin_user):
        ticket = _ticket()
        resolve_ticket(ticket.id, admin_user.id, "", CLOSE)
        ticket.refresh_from_db()
        assert ticket.status == Ticket.Status.CLOSED
        assert ticket.closed is not None
        assert ticket.response is None
        assert not mail.outbox

    def test_close_with_text_replies_first(self, admin_user, django_capture_on_commit_callbacks):
        ticket = _ticket()
        with django_capture_on_commit_callbacks(execute=True):
            resolve_ticket(ticket.id, admin_user.id, "Fixed.", CLOSE)
        ticket.refresh_from_db()
        assert (ticket.status, ticket.response) == (Ticket.Status.CLOSED, "Fixed.")
        assert len(mail.outbox) == 1

    def test_a_closed_ticket_cannot_be_resolved(self, admin_user):
        ticket = _ticket(status=Ticket.Status.CLOSED)
        with pytest.raises(TicketError):
            resolve_ticket(ticket.id, admin_user.id, "Late", RESPOND)

    @pytest.mark.parametrize(("ticket_id", "action"), [(999999, RESPOND), (None, "delete")])
    def test_unknown_ticket_or_action(self, admin_user, ticket_id, action):
        ticket_id = ticket_id or _ticket().id
        with pytest.raises(TicketError):
            resolve_ticket(ticket_id, admin_user.id, "Hi", action)

    def test_huge_text_is_refused(self, admin_user):
        ticket = _ticket()
        with pytest.raises(TicketError):
            resolve_ticket(ticket.id, admin_user.id, "x" * 6000, CLOSE)

    def test_email_failure_keeps_the_answer_and_logs(
        self, admin_user, caplog, django_capture_on_commit_callbacks
    ):
        ticket = _ticket()
        with (
            mock.patch("apps.support.tasks.send_mail", side_effect=OSError("SES down")),
            caplog.at_level(logging.ERROR, logger="apps.support.tasks"),
            django_capture_on_commit_callbacks(execute=True),
        ):
            resolve_ticket(ticket.id, admin_user.id, "Answer", RESPOND)
        ticket.refresh_from_db()
        assert ticket.status == Ticket.Status.RESPONDED
        assert f"ticket {ticket.id}" in caplog.text


# --- pages -----------------------------------------------------------------


class TestQueuePage:
    def test_visitor_gets_the_same_404_as_a_non_admin(self, client):
        """AQ3: one admin guard, and it does not confirm the page exists."""
        assert client.get(QUEUE).status_code == 404

    def test_non_admin_is_refused(self, client):
        user = UserFactory()
        client.login(username=user.username, password=DEFAULT_PASSWORD)
        assert client.get(QUEUE).status_code == 404
        ticket = _ticket()
        url = reverse("support_admin:resolve", args=[ticket.id])
        assert client.post(url, {"action": "close"}).status_code == 404

    def test_admin_sees_open_tickets(self, admin_client):
        _ticket(body="Guest question")
        _ticket(body="Closed one", status=Ticket.Status.CLOSED)
        html = admin_client.get(QUEUE).content.decode()
        assert "Guest question" in html
        assert "guest &middot; asker@example.com" in html
        assert "Closed one" not in html

    def test_empty_queue(self, admin_client):
        assert "No open tickets." in admin_client.get(QUEUE).content.decode()

    def test_reply_redirects_with_a_notice(self, admin_client, django_capture_on_commit_callbacks):
        ticket = _ticket()
        url = reverse("support_admin:resolve", args=[ticket.id])
        with django_capture_on_commit_callbacks(execute=True):
            response = admin_client.post(url, {"action": "respond", "text": "Done"}, follow=True)
        assert f"Ticket {ticket.id} answered." in response.content.decode()
        assert len(mail.outbox) == 1

    def test_close_removes_it(self, admin_client):
        ticket = _ticket(body="Bye")
        url = reverse("support_admin:resolve", args=[ticket.id])
        response = admin_client.post(url, {"action": "close"}, follow=True)
        html = response.content.decode()
        assert f"Ticket {ticket.id} closed." in html
        assert "Bye" not in html

    def test_failed_reply_keeps_the_draft(self, admin_client):
        ticket = _ticket()
        url = reverse("support_admin:resolve", args=[ticket.id])
        response = admin_client.post(url, {"action": "bogus", "text": "My draft"})
        assert response.status_code == 400
        html = response.content.decode()
        assert "Choose to reply or to close." in html
        assert "My draft</textarea>" in html

    def test_resolve_is_post_only(self, admin_client):
        ticket = _ticket()
        url = reverse("support_admin:resolve", args=[ticket.id])
        assert admin_client.get(url).status_code == 405

    def test_django_admin_links_to_the_queue(self, client):
        superuser = UserFactory(is_staff=True, is_superuser=True)
        client.login(username=superuser.username, password=DEFAULT_PASSWORD)
        html = client.get(reverse("admin:index")).content.decode()
        assert f'href="{QUEUE}"' in html


def _open_tickets(count=25):
    for index in range(count):
        _ticket(email=f"v{index}@example.com", body=f"q{index}")


def test_the_first_page_shows_one_page_of_tickets(admin_client):
    """The queue was one long page; it is now paged (issue #34)."""
    from apps.support.services import QUEUE_PAGE_SIZE

    _open_tickets()
    response = admin_client.get(QUEUE)

    assert len(response.context["tickets"]) == QUEUE_PAGE_SIZE
    assert response.context["total"] == 25
    assert response.context["page_count"] == 2


def test_the_next_page_shows_the_remainder(admin_client):
    from apps.support.services import QUEUE_PAGE_SIZE

    _open_tickets()
    response = admin_client.get(QUEUE, {"page": 2})

    assert len(response.context["tickets"]) == 25 - QUEUE_PAGE_SIZE
    assert response.context["page"] == 2


def test_a_page_past_the_end_is_the_last_page(admin_client):
    _open_tickets()
    response = admin_client.get(QUEUE, {"page": 99})

    assert response.status_code == 200
    assert response.context["page"] == 2


@pytest.mark.parametrize("junk", ["", "abc", "-3", "0"])
def test_junk_page_numbers_are_the_first_page(admin_client, junk):
    _open_tickets()
    response = admin_client.get(QUEUE, {"page": junk})

    assert response.context["page"] == 1
