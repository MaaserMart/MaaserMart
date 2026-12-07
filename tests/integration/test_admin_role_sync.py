"""Django admin edits to CHARITY_OWNER keep the charity-owner role in step (C5).

Approving a claim goes through the service, which grants the role. The admin
table itself was a write path that skipped it: a row added there gave a user no
dashboard (404) and a row removed there left the dashboard open.
"""

import pytest
from django.contrib.auth import get_user_model

from apps.accounts.models import CharityOwner, RoleAssignment
from tests.factories import CharityFactory

pytestmark = pytest.mark.django_db

OWNERS = "/django-admin/accounts/charityowner/"
ROLE = RoleAssignment.Role.CHARITY_OWNER


@pytest.fixture
def boss(client):
    user = get_user_model().objects.create_superuser("boss", "boss@example.com", "pw")
    client.force_login(user)
    return client


def owner():
    return get_user_model().objects.create_user("owner", "owner@example.com", "pw")


def test_adding_an_owner_row_grants_the_role(boss):
    user = owner()
    charity = CharityFactory()

    response = boss.post(f"{OWNERS}add/", {"user": user.id, "charity": charity.id})

    assert response.status_code == 302
    assert CharityOwner.objects.filter(user=user, charity=charity).exists()
    assert RoleAssignment.objects.filter(user=user, role=ROLE).exists()


def test_deleting_the_last_owner_row_revokes_the_role(boss):
    user = owner()
    row = CharityOwner.objects.create(user=user, charity=CharityFactory())
    RoleAssignment.objects.create(user=user, role=ROLE)

    response = boss.post(f"{OWNERS}{row.id}/delete/", {"post": "yes"})

    assert response.status_code == 302
    assert not CharityOwner.objects.filter(user=user).exists()
    assert not RoleAssignment.objects.filter(user=user, role=ROLE).exists()


def test_deleting_one_of_two_owner_rows_keeps_the_role(boss):
    user = owner()
    first = CharityOwner.objects.create(user=user, charity=CharityFactory())
    CharityOwner.objects.create(user=user, charity=CharityFactory())
    RoleAssignment.objects.create(user=user, role=ROLE)

    boss.post(f"{OWNERS}{first.id}/delete/", {"post": "yes"})

    assert RoleAssignment.objects.filter(user=user, role=ROLE).exists()


def test_bulk_deleting_owner_rows_revokes_each_role(boss):
    user = owner()
    rows = [CharityOwner.objects.create(user=user, charity=CharityFactory()) for _ in range(2)]
    RoleAssignment.objects.create(user=user, role=ROLE)

    response = boss.post(
        OWNERS, {"action": "delete_selected", "_selected_action": [row.id for row in rows]}
    )

    assert response.status_code == 200
    # The confirmation page is shown first; the same ids posted with `post=yes` do it.
    boss.post(
        OWNERS,
        {
            "action": "delete_selected",
            "_selected_action": [row.id for row in rows],
            "post": "yes",
        },
    )
    assert not RoleAssignment.objects.filter(user=user, role=ROLE).exists()
