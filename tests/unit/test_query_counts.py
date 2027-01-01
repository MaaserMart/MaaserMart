"""The pages that used to cost a query per row stay flat (P1, P2, P4).

The audit measured the owner dashboard at 44 queries for five charities and the
approval queue at 45 for forty requests. These tests do not pin an exact number
(that changes with unrelated page work); they pin the shape: adding rows to the
page must not add queries.
"""

from unittest import mock
from uuid import uuid4

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.accounts import services as accounts
from apps.accounts.context_processors import _state
from apps.accounts.models import CharityOwner, RoleAssignment
from apps.approvals.models import ApprovalRequest, OwnerClaimRequest
from tests.factories import CharityFactory, UserFactory

pytestmark = pytest.mark.django_db


def _queries(client, url):
    with CaptureQueriesContext(connection) as queries:
        assert client.get(url).status_code == 200
    return len(queries)


def _owner_with(charity_count):
    user = UserFactory()
    RoleAssignment.objects.create(user=user, role=RoleAssignment.Role.CHARITY_OWNER)
    for _ in range(charity_count):
        CharityOwner.objects.create(user=user, charity=CharityFactory())
    return user


def _claim():
    user = UserFactory()
    request = ApprovalRequest.objects.create(
        submitted_by=user, kind=ApprovalRequest.Kind.OWNER_CLAIM, batch_id=uuid4()
    )
    OwnerClaimRequest.objects.create(approval_request=request, charity_id=CharityFactory().id)


def test_the_owner_dashboard_cost_does_not_grow_with_charities(client):
    client.force_login(_owner_with(1))
    one = _queries(client, reverse("dashboards:charity_owner"))

    client.force_login(_owner_with(6))
    six = _queries(client, reverse("dashboards:charity_owner"))

    assert six == one


def test_the_approval_queue_cost_does_not_grow_with_requests(client):
    client.force_login(UserFactory(is_superuser=True))
    _claim()
    one = _queries(client, reverse("approvals:queue"))

    for _ in range(5):
        _claim()
    six = _queries(client, reverse("approvals:queue"))

    assert six == one


def test_the_account_nav_asks_for_the_roles_once():
    user = UserFactory()
    RoleAssignment.objects.create(user=user, role=RoleAssignment.Role.MEMBER)
    RoleAssignment.objects.create(user=user, role=RoleAssignment.Role.RABBI)

    with mock.patch(
        "apps.accounts.context_processors.find_role", wraps=accounts.find_role
    ) as find_role:
        _state(user)

    assert find_role.call_count == 1
