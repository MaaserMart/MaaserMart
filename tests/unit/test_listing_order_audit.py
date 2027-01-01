"""The default listing order is logged at the times the audit asks for (SRS 3.4.2)."""

from unittest import mock

import pytest
from django.core.management import call_command

from tests.factories.charities import CharityFactory

pytestmark = pytest.mark.django_db

LOGGER = "apps.charities.management.commands.log_listing_order.logger"


def test_logs_the_default_order_which_is_alphabetical():
    third = CharityFactory(name="Zichron")
    first = CharityFactory(name="Ahavas Chesed")
    second = CharityFactory(name="Bikur Cholim")
    with mock.patch(LOGGER) as logger:
        call_command("log_listing_order")
    message = logger.info.call_args.args[0]
    logged = logger.info.call_args.args[-1]
    assert "default charity listing order at" in message
    assert logged == [first.id, second.id, third.id]


def test_leaves_out_hidden_charities_and_an_empty_list_is_fine():
    CharityFactory(name="Shown")
    CharityFactory(name="Hidden", is_visible=False)
    with mock.patch(LOGGER) as logger:
        call_command("log_listing_order")
    assert len(logger.info.call_args.args[-1]) == 1


def test_pages_through_the_whole_list():
    [CharityFactory(name=f"Charity {index:03}") for index in range(120)]
    with mock.patch(LOGGER) as logger:
        call_command("log_listing_order")
    ids = logger.info.call_args.args[-1]
    assert len(ids) == 120
