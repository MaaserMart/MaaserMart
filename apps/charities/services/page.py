"""The charity page and its reviews (§6.2.7)."""

from django.core.exceptions import PermissionDenied, ValidationError

from apps.accounts import services as accounts

from ..contracts import CharityPage
from ..models import Review
from ..repositories import CharityRepository

# §6.2.7's page shows one charity in full. It is read through the repository so
# the page and the listing cards compute the same derived values (D-044, D-051).


def get_charity_page(repository: CharityRepository, charity_id: int) -> CharityPage | None:
    """One charity in full, or None when no row has that id."""
    return repository.detail(charity_id)


def get_link_url(repository: CharityRepository, charity_id: int, link_id: int) -> str | None:
    """The safe target of one of a charity's links, or None."""
    return repository.link_url(charity_id, link_id)


def get_user_review(user, charity_id: int) -> Review | None:
    """Return the member's existing review, if any, for editing."""
    if not user.is_authenticated:
        raise PermissionDenied
    return Review.objects.filter(author=user, charity_id=charity_id).first()


def save_review(user, charity_id: int, rating: int, body: str = "") -> None:
    """Create or replace the member's review; the database enforces uniqueness.

    Only a member may review (§8.7, UC-05). A signed-in rabbi, charity owner or
    applicant is not one unless they added the member role (D-YOSEF-roles-separate).
    Validate here as well as on the form, since callers of this service do not
    necessarily use the web form.
    """
    if not user.is_authenticated or not accounts.is_member(user.id):
        raise PermissionDenied
    if isinstance(rating, bool) or not isinstance(rating, int) or not 1 <= rating <= 5:
        raise ValidationError("Choose a rating from 1 to 5.")
    Review.objects.update_or_create(
        author=user, charity_id=charity_id, defaults={"rating": rating, "body": body or ""}
    )
