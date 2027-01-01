"""The accounts services — identities."""

from __future__ import annotations

from apps.accounts.repositories import RabbiIdentity

from ._repository import _repo

# One repository for the app, so a caller can swap it by passing another (the
# same seam the other apps use).


def search_rabbis(term: str = "") -> tuple[RabbiIdentity, ...]:
    """Every rabbi's public identity, optionally narrowed by a typed term (§6.2.4).

    The listing's Haskamos filter needs this list (D-045), and the charity page
    needs the identity of the rabbis who endorsed one charity. `term` matches
    the display name and the account name, case-insensitively, so a search box
    can be put on the group later without a second function. An empty term
    returns every rabbi, which is what the filter's checkbox list shows.
    """
    return _repo.search_rabbis(term)


def rabbi_identities(user_ids) -> dict[int, RabbiIdentity]:
    """The identities of the given rabbis, keyed by user id.

    A user with no RABBI_PROFILE (a haskama whose author never completed the
    profile) is left out of the result; the caller decides what to show then
    rather than getting a made-up name.
    """
    return _repo.rabbi_identities(user_ids)


def emails(user_ids) -> dict[int, str]:
    """The email addresses of the given users, keyed by id. For admins' eyes only."""
    return _repo.emails(user_ids)


def usernames(user_ids) -> dict[int, str]:
    """The account names of the given users, keyed by id, for showing authorship."""
    return _repo.usernames(user_ids)


def save_rabbi_profile(user_id, display_name, title):
    """Save the name and title a rabbi applied with (§5.2.3), replacing any earlier ones.

    The profile is public only once the user holds the rabbi role (see search_rabbis).
    """
    _repo.save_rabbi_profile(user_id, display_name, title)
