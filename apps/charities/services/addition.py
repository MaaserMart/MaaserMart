"""Adding a charity and spotting one that is already there (§6.2.14)."""

from django.db import transaction

from ..models import Charity, Link
from .lookups import CharityChoice
from .writes import _clean_value

LINK_KINDS = tuple(Link.Kind.values)

SIMILAR_LIMIT = 10


def create_charity(name, tagline=None, description=None, links=None) -> int:
    """Save a requested charity, hidden until an admin approves it (D-038). Returns its id.

    `links` maps a link kind ("website_donate", …) to a URL; empty ones are skipped.
    Approvals calls this inside its own transaction, so the charity and its
    request are saved together or not at all.
    """
    name = (name or "").strip()
    if not name:
        raise ValueError("A charity needs a name")
    links = links or {}
    unknown = set(links) - set(LINK_KINDS)
    if unknown:
        raise ValueError(f"Not a link kind: {', '.join(sorted(unknown))}")
    with transaction.atomic():
        charity = Charity.objects.create(
            name=name,
            tagline=_clean_value("tagline", tagline),
            description=_clean_value("description", description),
        )
        for kind, url in links.items():
            url = (url or "").strip()
            if url:
                Link.objects.create(charity=charity, kind=kind, url=url)
    return charity.pk


def _link_key(url: str) -> str:
    """A URL reduced to what a typo in the name can't change: no scheme, www. or end slash."""
    url = (url or "").strip().lower()
    for prefix in ("https://", "http://"):
        if url.startswith(prefix):
            url = url[len(prefix) :]
    if url.startswith("www."):
        url = url[len("www.") :]
    return url.rstrip("/")


def find_similar_charities(name, urls=()) -> tuple[CharityChoice, ...]:
    """Published charities that may be the one being requested (§6.2.14, §8.13).

    A match is the same name, ignoring capitals and spaces at the ends, or any of
    the same links, ignoring http/https, "www." and a slash at the end (a
    misspelled name still has the same website). Hidden charities are left out,
    because the person asking can't see them.
    """
    ids = set()
    name = (name or "").strip()
    if name:
        ids.update(
            Charity.objects.filter(is_visible=True, name__iexact=name).values_list("pk", flat=True)
        )
    for url in urls:
        key = _link_key(url)
        if not key:
            continue
        candidates = Link.objects.filter(charity__is_visible=True, url__icontains=key)
        ids.update(link.charity_id for link in candidates if _link_key(link.url) == key)
    rows = Charity.objects.filter(pk__in=ids).only("id", "name").order_by("name", "id")
    return tuple(CharityChoice(id=row.id, name=row.name) for row in rows[:SIMILAR_LIMIT])
