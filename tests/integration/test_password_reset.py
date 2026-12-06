"""Password reset by email (SRS FR 14-16, D-088)."""

import re

import pytest
from django.core import mail
from django.urls import reverse

from tests.factories import UserFactory

pytestmark = pytest.mark.django_db

RESET = reverse("accounts:password_reset")
DONE = reverse("accounts:password_reset_done")


def link_from_last_email():
    """The reset path in the email's body, or None if nothing was sent."""
    if not mail.outbox:
        return None
    return re.search(r"https?://\S+/accounts/password-reset/[^\s]+", mail.outbox[-1].body).group()


def test_the_form_is_public(client):
    response = client.get(RESET)
    assert response.status_code == 200
    assert b"Reset your password" in response.content


def test_an_account_with_the_address_gets_a_link(client):
    user = UserFactory(email="owner@example.org")

    response = client.post(RESET, {"email": "OWNER@example.org"})

    assert response.status_code == 302 and response.url == DONE
    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == ["owner@example.org"]
    path = link_from_last_email().split("testserver", 1)[1]
    confirm = client.get(path)
    assert confirm.status_code == 200
    assert b"Choose a new password" in confirm.content
    assert user.pk  # the account exists; the link names it


def test_an_unknown_address_looks_exactly_the_same_and_sends_nothing(client):
    response = client.post(RESET, {"email": "nobody@example.org"})

    assert response.status_code == 302 and response.url == DONE
    assert mail.outbox == []


def test_a_bad_address_is_refused(client):
    response = client.post(RESET, {"email": "not-an-address"})
    assert response.status_code == 400
    assert b"valid email" in response.content
    assert mail.outbox == []


def test_link_requests_are_capped_per_network(client):
    for _ in range(5):
        assert client.post(RESET, {"email": "nobody@example.org"}).status_code == 302
    assert client.post(RESET, {"email": "nobody@example.org"}).status_code == 429


def test_the_new_password_is_checked_and_saved(client):
    user = UserFactory(email="owner@example.org")
    client.post(RESET, {"email": user.email})
    path = link_from_last_email().split("testserver", 1)[1]

    mismatch = client.post(path, {"password": "a-good-password-1", "confirm": "different-1"})
    assert mismatch.status_code == 400
    assert b"match." in mismatch.content
    weak = client.post(path, {"password": "short", "confirm": "short"})
    assert weak.status_code == 400
    assert b"too short" in weak.content.lower()

    response = client.post(path, {"password": "a-good-password-1", "confirm": "a-good-password-1"})
    assert response.status_code == 302
    assert response.url == f"{reverse('accounts:login')}?reset=done"
    user.refresh_from_db()
    assert user.check_password("a-good-password-1")


def test_a_used_link_stops_working(client):
    user = UserFactory(email="owner@example.org")
    client.post(RESET, {"email": user.email})
    path = link_from_last_email().split("testserver", 1)[1]
    client.post(path, {"password": "a-good-password-1", "confirm": "a-good-password-1"})

    reused = client.get(path)
    assert reused.status_code == 400
    assert b"This link doesn't work" in reused.content


@pytest.mark.parametrize("uid,token", [("bad", "bad"), ("MQ", "bad-token")])
def test_a_bad_link_is_refused(client, uid, token):
    response = client.get(reverse("accounts:password_reset_confirm", args=[uid, token]))
    assert response.status_code == 400
    assert b"This link doesn't work" in response.content
