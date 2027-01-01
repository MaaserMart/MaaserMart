"""Each dashboard checks its own role on the server, on every request (issue #88).

The integration tests walk the journeys; this file pins the guard itself, because
dashboards is the one app allowed to call every other app's services (D-022) and a
change in any of them lands here first.
"""

import pytest
from django.urls import reverse

from apps.accounts.models import RoleAssignment
from tests.factories import UserFactory

pytestmark = pytest.mark.django_db

DASHBOARDS = {
    "owner": "dashboards:charity_owner",
    "admin": "dashboards:admin",
    "rabbi": "dashboards:rabbi",
    "member": "dashboards:member",
}


def member():
    user = UserFactory()
    RoleAssignment.objects.get_or_create(user=user, role=RoleAssignment.Role.MEMBER)
    return user


def rabbi():
    user = member()
    RoleAssignment.objects.get_or_create(user=user, role=RoleAssignment.Role.RABBI)
    return user


def charity_owner():
    user = member()
    RoleAssignment.objects.get_or_create(user=user, role=RoleAssignment.Role.CHARITY_OWNER)
    return user


def admin():
    return UserFactory(is_staff=True, is_superuser=True)


@pytest.mark.parametrize(
    ("page", "allowed"),
    [
        ("owner", charity_owner),
        ("admin", admin),
        ("rabbi", rabbi),
        ("member", member),
    ],
)
def test_the_holders_role_opens_its_dashboard(client, page, allowed):
    client.force_login(allowed())

    assert client.get(reverse(DASHBOARDS[page])).status_code == 200


@pytest.mark.parametrize("page", ["owner", "admin", "rabbi"])
def test_another_roles_dashboard_is_a_404(client, page):
    """Typing another role's address must not let anyone in."""
    client.force_login(member())

    assert client.get(reverse(DASHBOARDS[page])).status_code == 404


@pytest.mark.parametrize("page", ["owner", "admin", "rabbi"])
def test_a_visitor_gets_the_same_404_as_another_role(client, page):
    """A visitor costs no query: the role guard refuses before any login redirect."""
    assert client.get(reverse(DASHBOARDS[page])).status_code == 404


def test_a_visitor_at_the_member_dashboard_is_sent_to_log_in(client):
    """The member dashboard is behind @login_required, which is the one that redirects."""
    response = client.get(reverse("dashboards:member"))

    assert response.status_code == 302
    assert reverse("accounts:login") in response["Location"]


def test_a_member_without_the_role_is_refused_even_with_a_stacked_role(client):
    """A rabbi who is not a charity owner cannot see the owner dashboard."""
    client.force_login(rabbi())

    assert client.get(reverse("dashboards:charity_owner")).status_code == 404


def test_the_nav_dashboard_goes_to_the_member_dashboard_for_a_member(client):
    """A rabbi who is also a member reaches his own dashboard from its own nav tab."""
    client.force_login(rabbi())

    response = client.get(reverse("dashboards:dashboard"))

    assert response.status_code == 302
    assert response["Location"] == reverse("dashboards:member")


def test_the_nav_dashboard_falls_back_to_where_login_lands_without_the_member_role(client):
    client.force_login(admin())

    response = client.get(reverse("dashboards:dashboard"))

    assert response.status_code == 302
    assert response["Location"] == reverse("dashboards:admin")


def test_the_django_admin_front_page_links_both_queues(client):
    """§6.2.13.7: the admin's Django page carries the links its custom page carries."""
    client.force_login(admin())

    html = client.get(reverse("admin:index")).content.decode()

    assert reverse("approvals:queue") in html
    assert reverse("support_admin:tickets") in html
