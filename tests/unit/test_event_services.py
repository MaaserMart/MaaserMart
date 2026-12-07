"""The events app's public interface (§6.1)."""

import pytest

from apps.events.models import Event
from apps.events.repositories import CharityActivity
from apps.events.services import activity_counts, record_event
from tests.factories import CharityFactory

pytestmark = pytest.mark.django_db


def test_record_event_stores_the_event():
    charity = CharityFactory()
    record_event(charity.id, "view")
    assert Event.objects.get().action == Event.Action.VIEW


def test_activity_counts_can_read_from_any_repository():
    """The repository seam: a fake implementation needs no database."""

    class FakeEvents:
        def activity_counts(self, charity_ids):
            assert list(charity_ids) == [1, 2]
            return {1: CharityActivity(views=3, link_clicks=1, links={9: 1})}

    counts = activity_counts([1, 2], FakeEvents())
    assert counts[1].views == 3
    assert 2 not in counts


def test_record_event_rejects_an_unknown_action():
    charity = CharityFactory()
    with pytest.raises(ValueError, match="charity_updatd"):
        record_event(charity.id, "charity_updatd")
    assert not Event.objects.exists()


@pytest.mark.django_db(transaction=True)
def test_record_event_names_a_reference_that_does_not_exist():
    """A missing charity is a ValueError with the id, not a raw IntegrityError (B6)."""
    with pytest.raises(ValueError, match="charity_id=999999"):
        record_event(999_999, "view")
    assert not Event.objects.exists()
