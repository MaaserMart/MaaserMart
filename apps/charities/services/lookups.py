"""The small reads other apps need, without their own query (D-006, D-072).

Support picks a charity by name, the chatbot asks for cards and names, and the
dashboards read recommendation and history lookups here rather than in
charities' tables.
"""

from dataclasses import dataclass
from functools import reduce
from operator import or_
from urllib.parse import urlsplit

from django.contrib.postgres.search import SearchHeadline, SearchQuery, SearchRank, SearchVector
from django.db.models import Exists, OuterRef
from django.db.models.functions import Coalesce

from ..contracts import CharityCard, CharityPage
from ..filters import CharityFilters, clamp_number
from ..models import Charity, CharityDomain, CharityLocation, Link
from ..repositories import (
    CharityRepository,
    DjangoCharityRepository,
    DjangoFilterOptionsRepository,
    FilterOptionsRepository,
)
from ..search import MAX_TERM_LENGTH, Search
from ..sorting import MECHANISMS, RATING, CharitySort

# Small reads other apps need without a whole listing page: support's report form
# picks a charity by name (D-072). They return `CharityChoice`, never a model row.
#
# The two that read through a repository take one as an argument (issue #79): a test
# hands in a fake, and the default is built here rather than inside each function, so
# there is one place that decides which implementation a read uses. Apps that may not
# import charities' internals call these without the argument, as they always have.


@dataclass(frozen=True)
class CharityChoice:
    """A charity as a pick list shows it: its id and its name."""

    id: int
    name: str


CHARITY_LOOKUP_LIMIT = 10


def _normalise_term(term: str) -> str:
    """A typed term reduced the way `search.from_query` reduces a URL's term."""
    return " ".join((term or "").split())


def find_charities_by_name(
    term: str, limit: int = CHARITY_LOOKUP_LIMIT
) -> tuple[CharityChoice, ...]:
    """Published charities whose name contains `term`, case-insensitively, A to Z.

    An empty or blank term matches nothing, so a pick list never dumps the table.

    The term is read through `Search`, the same value object the listing's search
    bar uses, so the two agree on what a term is: runs of whitespace collapse to
    one space, a term longer than `MAX_TERM_LENGTH` is not a search, and case never
    matters (issue #80). Only the name is matched here — a pick list that matched a
    tagline would offer a charity whose name the reader did not type.
    """
    search = Search(term=_normalise_term(term))
    if search.is_empty:
        return ()
    term = search.term
    limit = max(1, min(limit, CHARITY_LOOKUP_LIMIT))
    rows = (
        Charity.objects.filter(is_visible=True, name__icontains=term)
        .only("id", "name")
        .order_by("name", "id")
    )
    return tuple(CharityChoice(id=row.id, name=row.name) for row in rows[:limit])


def get_charity_choice(charity_id) -> CharityChoice | None:
    """One published charity's id and name, or None when there's none with that id."""
    try:
        charity_id = int(charity_id)
    except (TypeError, ValueError):
        return None
    row = Charity.objects.filter(pk=charity_id, is_visible=True).only("id", "name").first()
    return None if row is None else CharityChoice(id=row.id, name=row.name)


@dataclass(frozen=True)
class CharityExcerpt:
    """One charity's relevant text, for a reader who described a need, not a name."""

    id: int
    name: str
    excerpt: str


# How much of the description a retrieval result carries, so a handful of
# excerpts cannot fill the model's context (D-092, the loop's MAX_RESULT_CHARS).
EXCERPT_WORDS = 60
# Fewer results than the name pick list: each carries an excerpt, and the model
# reads all of them (D-092).
RETRIEVAL_RESULT_LIMIT = 5


def search_charities_by_text(
    term: str,
    limit: int = RETRIEVAL_RESULT_LIMIT,
    *,
    domain: str = "",
    location: str = "",
    options_repository: FilterOptionsRepository | None = None,
) -> tuple[CharityExcerpt, ...]:
    """Published charities whose written text matches `term`, best match first.

    This is the chatbot's retriever for a member who describes a need ("help for
    new mothers") rather than a name. Postgres ranks the match with the same
    full-text machinery that powers search, over the name, the tagline and the
    description, and `SearchHeadline` returns the few words around the match so
    the model can quote the source instead of summarising the whole page
    (D-092). Nothing is stored: the index is built per query, which is enough for
    a catalogue this size and needs no new table.

    `domain` and `location` narrow the hits the same way the listing filters do:
    a name that matches no option yields no hits rather than being ignored (D-117).
    """
    term = " ".join((term or "").split())
    if not term:
        return ()
    options = options_repository or DjangoFilterOptionsRepository()
    domains = _matching_ids(options.domains(), domain)
    locations = _matching_ids(options.locations(), location)
    if domains == () or locations == ():
        return ()
    # Any of the member's words is a match, and the rank puts pages that share
    # more of them first. `plain` mode would AND them, so "help for new mothers"
    # missed a page that says "helper" and "mothers" but never "help".
    query = reduce(or_, (SearchQuery(word, config="english") for word in term.split()))
    vector = (
        SearchVector("name", weight="A", config="english")
        + SearchVector("tagline", weight="B", config="english")
        + SearchVector("description", weight="C", config="english")
    )
    queryset = Charity.objects.filter(is_visible=True)
    if domains:
        queryset = queryset.filter(
            Exists(CharityDomain.objects.filter(charity=OuterRef("pk"), domain__in=domains))
        )
    if locations:
        queryset = queryset.filter(
            Exists(CharityLocation.objects.filter(charity=OuterRef("pk"), location__in=locations))
        )
    rows = (
        # `document=query` is the real match test; ts_rank alone returns a tiny
        # non-zero number for a row that shares no term, which is not a match.
        queryset.annotate(document=vector)
        .filter(document=query)
        .annotate(rank=SearchRank(vector, query))
        .annotate(
            excerpt=SearchHeadline(
                Coalesce("description", "tagline"),
                query,
                config="english",
                start_sel="",
                stop_sel="",
                max_words=EXCERPT_WORDS,
                # Postgres trims ts_headline to a fragment around the matches; with
                # only MaxWords=60 a short description lost its first half (meal and
                # cleaning help for new mothers). MinWords keeps a full window.
                min_words=EXCERPT_WORDS - 1,
            )
        )
        .order_by("-rank", "name", "id")[: max(1, min(limit, RETRIEVAL_RESULT_LIMIT))]
    )
    return tuple(
        CharityExcerpt(
            id=row.id,
            name=row.name,
            excerpt=" ".join((row.excerpt or row.tagline or "").split()),
        )
        for row in rows
    )


def get_charity_choices(charity_ids) -> dict[int, CharityChoice]:
    """Id and name for each existing charity among `charity_ids`, keyed by id."""
    ids = {int(i) for i in charity_ids if i is not None}
    if not ids:
        return {}
    rows = Charity.objects.filter(pk__in=ids).only("id", "name")
    return {row.id: CharityChoice(id=row.id, name=row.name) for row in rows}


# The chatbot's model asks for charities through these read-only calls (D-076).
# They read the same repository as the listing and the charity page, so the
# chatbot sees exactly what a visitor can see, and they return the same
# contracts, never model rows.

CHAT_RESULT_LIMIT = 5
MAX_SEARCH_RESULTS = 10


def _matching_ids(options, wanted: str) -> tuple[int, ...] | None:
    """Ids of the options whose label contains `wanted`; None when nothing is asked."""
    wanted = (wanted or "").strip().lower()
    if not wanted:
        return None
    return tuple(
        option.id
        for option in options
        if wanted in (option.label if hasattr(option, "label") else option.name).lower()
    )


def search_charities(
    term: str = "",
    *,
    domain: str = "",
    location: str = "",
    haskama_rabbi: str = "",
    min_rating: int | None = None,
    min_reviews: int | None = None,
    min_approving_haskamas: int | None = None,
    max_disapproving_haskamas: int | None = None,
    sort: str = RATING.value,
    limit: int | None = None,
    repository: CharityRepository | None = None,
    options_repository: FilterOptionsRepository | None = None,
) -> tuple[CharityCard, ...]:
    """Up to `limit` charities matching the listing's search and filters, best first.

    The repeatable filters (`domain`, `location`, `haskama_rabbi`) are matched by
    label, case-insensitively, against the filter options; one that matches no
    option yields no charities rather than being ignored. The numeric filters are
    clamped into their scale the same way the listing clamps a URL (§6.2.4).
    `sort` is a §6.2.5 mechanism value; an unknown one means highest rated.
    Nothing asked for at all returns nothing, so a caller with an empty box never
    dumps the table (§6.2.9.6).
    """
    term = " ".join((term or "").split())
    if len(term) > MAX_TERM_LENGTH:
        return ()
    options = options_repository or DjangoFilterOptionsRepository()
    domains = _matching_ids(options.domains(), domain)
    locations = _matching_ids(options.locations(), location)
    haskama_rabbis = _matching_ids(options.rabbis(), haskama_rabbi)
    if domains == () or locations == () or haskama_rabbis == ():
        return ()
    filters = CharityFilters(
        domains=domains or (),
        locations=locations or (),
        haskama_rabbis=haskama_rabbis or (),
        min_rating=clamp_number("min_rating", min_rating),
        min_reviews=clamp_number("min_reviews", min_reviews),
        min_approving_haskamas=clamp_number("min_approving_haskamas", min_approving_haskamas),
        max_disapproving_haskamas=clamp_number(
            "max_disapproving_haskamas", max_disapproving_haskamas
        ),
    )
    if not term and filters.is_empty:
        return ()
    mechanism = next((m for m in MECHANISMS if m.value == sort), RATING)
    wanted = MAX_SEARCH_RESULTS if limit is None else max(1, min(limit, MAX_SEARCH_RESULTS))
    # Only approved charities, like the listing (D-YOSEF-published-only).
    return (repository or DjangoCharityRepository()).page(
        offset=0,
        limit=wanted,
        filters=filters,
        sort=CharitySort(mechanism, mechanism.descending_by_default),
        search=Search(term=term),
    )


def browse_charities(
    sort: str = RATING.value,
    *,
    limit: int = CHAT_RESULT_LIMIT,
    repository: CharityRepository | None = None,
) -> tuple[CharityCard, ...]:
    """Published charities with no filter or search, in `sort` order.

    The listing's own search_charities deliberately returns nothing when nothing is
    asked for, so an empty search bar never dumps the table (§6.2.9.6). The chatbot
    does sometimes need the catalogue itself — "which charities are highest rated?"
    — and gets it through this read instead of an empty search (D-116).
    """
    mechanism = next((m for m in MECHANISMS if m.value == sort), RATING)
    wanted = max(1, min(limit, MAX_SEARCH_RESULTS))
    return (repository or DjangoCharityRepository()).page(
        offset=0,
        limit=wanted,
        filters=CharityFilters(),
        sort=CharitySort(mechanism, mechanism.descending_by_default),
        search=Search(),
    )


def get_charity(charity_id, repository: CharityRepository | None = None) -> CharityPage | None:
    """One charity in full, as its page shows it, or None."""
    try:
        charity_id = int(charity_id)
    except (TypeError, ValueError):
        return None
    return (repository or DjangoCharityRepository()).detail(charity_id)


def domain_names(options_repository: FilterOptionsRepository | None = None) -> tuple[str, ...]:
    """Every domain's name, as the Domain filter offers them."""
    options = options_repository or DjangoFilterOptionsRepository()
    return tuple(option.name for option in options.domains())


@dataclass(frozen=True)
class RecommendationCharity:
    """The public fields and classification needed by recommendations."""

    id: int
    name: str
    tagline: str | None
    is_visible: bool
    domain_ids: frozenset[int]
    location_ids: frozenset[int]
    domain_names: tuple[str, ...] = ()
    location_labels: tuple[str, ...] = ()
    domain_labels: tuple[tuple[int, str], ...] = ()
    location_labels_by_id: tuple[tuple[int, str], ...] = ()


def recommendation_charities(history_ids) -> tuple[RecommendationCharity, ...]:
    """Published candidates plus historical charities needed to calculate signals.

    An unpublished charity may still contribute to a member's past preferences,
    but is never itself a recommendation.
    """
    from django.db.models import Q

    rows = Charity.objects.filter(Q(is_visible=True) | Q(pk__in=history_ids)).prefetch_related(
        "domains", "locations"
    )
    return tuple(
        RecommendationCharity(
            id=row.pk,
            name=row.name,
            tagline=row.tagline,
            is_visible=row.is_visible,
            domain_ids=frozenset(domain.pk for domain in row.domains.all()),
            location_ids=frozenset(location.pk for location in row.locations.all()),
            domain_names=tuple(sorted(domain.name for domain in row.domains.all())),
            location_labels=tuple(
                sorted(
                    f"{location.name}, {location.region}, {location.country}"
                    for location in row.locations.all()
                )
            ),
            domain_labels=tuple(sorted((domain.pk, domain.name) for domain in row.domains.all())),
            location_labels_by_id=tuple(
                sorted(
                    (
                        location.pk,
                        f"{location.name}, {location.region}, {location.country}",
                    )
                    for location in row.locations.all()
                )
            ),
        )
        for row in rows
    )


def charity_names(charity_ids) -> dict[int, str]:
    """Resolve charity IDs for history without exposing another app's models."""
    return dict(Charity.objects.filter(pk__in=charity_ids).values_list("pk", "name"))


@dataclass(frozen=True)
class HistoryLink:
    """Current details of an outbound link for a member's activity history."""

    label: str
    url: str


def history_links(link_ids) -> dict[tuple[int, int], HistoryLink]:
    """Resolve links in bulk; unsafe or deleted links are treated as unavailable.

    The key includes the charity id, so an inconsistent event cannot present
    a link belonging to another charity. EVENT stores an id, not a URL snapshot;
    returned details are the link's current values.
    """
    links = {}
    for link in Link.objects.filter(pk__in=link_ids).only("id", "charity_id", "kind", "url"):
        try:
            parsed = urlsplit(link.url)
            safe = parsed.scheme.lower() in ("http", "https") and bool(parsed.netloc)
        except ValueError:
            safe = False
        if safe:
            links[link.charity_id, link.id] = HistoryLink(
                label=link.get_kind_display(), url=link.url
            )
    return links
