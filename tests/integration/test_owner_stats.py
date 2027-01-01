"""The numbers on the charity owner dashboard (§6.2.12, FR 10, UC-09).

The router tests prove who may open the page and whose charities it lists; these
prove the page actually carries the engagement and the feedback. Views and clicks
are recorded through events' services and read through charities' stats, so an
owner and a visitor can never be shown different numbers for the same charity.
"""

import re

import pytest
from django.urls import reverse

from apps.accounts.models import RoleAssignment
from apps.events import services as events
from tests.factories.accounts import CharityOwnerFactory, RoleAssignmentFactory, UserFactory
from tests.factories.charities import (
    CharityFactory,
    HaskamaFactory,
    LinkFactory,
    ReviewFactory,
)

pytestmark = pytest.mark.django_db

OWNER = "/dashboard/owner/"


def text(response):
    """The page's words with the tags taken out, so markup can change (D-111)."""
    html = response.content.decode()
    links = re.findall(r'href="[^"]*"', html)
    words = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))
    return words + " " + " ".join(links)


def owner():
    user = UserFactory()
    RoleAssignmentFactory(user=user, role=RoleAssignment.Role.CHARITY_OWNER)
    return user


def test_one_owner_sees_views_and_clicks_per_link(client):
    """§6.2.12.2: page views and link clicks, numbers only, split by link."""
    user = owner()
    charity = CharityFactory(name="Hatzalah")
    CharityOwnerFactory(user=user, charity=charity)
    donate = LinkFactory(charity=charity, kind="website_donate")
    about = LinkFactory(charity=charity, kind="website_about")
    for _ in range(3):
        events.record_event(charity.pk, "view")
    for _ in range(2):
        events.record_event(charity.pk, "link_click", link_id=donate.pk)
    events.record_event(charity.pk, "link_click", link_id=about.pk)

    client.force_login(user)
    page = text(client.get(OWNER))

    assert "Hatzalah" in page
    assert "3 page views" in page
    assert "3 link clicks" in page
    assert "Donate" in page and "2 clicks" in page
    assert "About" in page and "1 click " in page


def test_one_owner_sees_the_reviews_and_haskamas(client):
    """§6.2.12.2: the charity's reviews and haskamas, with the average and the verdict."""
    user = owner()
    charity = CharityFactory(name="Hatzalah")
    CharityOwnerFactory(user=user, charity=charity)
    ReviewFactory(charity=charity, rating=4, body="Worth giving to")
    HaskamaFactory(charity=charity, importance=9, body="A worthy cause")

    client.force_login(user)
    page = text(client.get(OWNER))

    assert "4.0 out of 5 from 1 review" in page
    assert "Worth giving to" in page
    assert "1 approving" in page
    assert "Importance 9/10" in page
    assert "A worthy cause" in page


def test_several_owners_charities_show_a_total_and_a_link_each(client):
    """§6.2.12.1: an owner of several gets the overview and a link to each one's page."""
    user = owner()
    first = CharityFactory(name="Hatzalah")
    second = CharityFactory(name="Bikur Cholim")
    CharityOwnerFactory(user=user, charity=first)
    CharityOwnerFactory(user=user, charity=second)
    for _ in range(2):
        events.record_event(first.pk, "view")
    events.record_event(second.pk, "view")

    client.force_login(user)
    page = text(client.get(OWNER))

    assert "Across 2 charities" in page
    assert "3 page views" in page
    assert f'href="{reverse("dashboards:owner_charity", args=[first.pk])}"' in page
    assert f'href="{reverse("dashboards:owner_charity", args=[second.pk])}"' in page


def test_one_charity_page_shows_that_charity_alone(client):
    """§6.2.12.2: the per-charity page carries its own numbers, not the owner's total."""
    user = owner()
    first = CharityFactory(name="Hatzalah")
    second = CharityFactory(name="Bikur Cholim")
    CharityOwnerFactory(user=user, charity=first)
    CharityOwnerFactory(user=user, charity=second)
    for _ in range(2):
        events.record_event(first.pk, "view")
    events.record_event(second.pk, "view")

    client.force_login(user)
    page = text(client.get(reverse("dashboards:owner_charity", args=[first.pk])))

    assert "Hatzalah" in page
    assert "2 page views" in page
    assert "Bikur Cholim" not in page


def test_a_review_with_no_rating_average_yet_says_so(client):
    """A charity with nothing on it is a real state, not a broken number (0 of 0)."""
    user = owner()
    charity = CharityFactory(name="Hatzalah")
    CharityOwnerFactory(user=user, charity=charity)

    client.force_login(user)
    page = text(client.get(OWNER))

    assert "No reviews yet" in page
    assert "This charity has no links yet." in page
