"""Public interface of the charities app.

Other apps call only the functions defined here, never this app's models.
"""

import enum
import logging
from dataclasses import dataclass
from urllib.parse import urlsplit

from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from apps.accounts import services as accounts
from apps.events import services as events

from .contracts import (
    CharityCard,
    CharityPage,
    DomainOption,
    LocationOption,
    OwnHaskama,
    RabbiOption,
)
from .filters import CharityFilters, FilterForm, dropped_note, sidebar_groups
from .models import Charity, Haskama, Link, Review
from .repositories import (
    CharityRepository,
    DjangoCharityRepository,
    DjangoFilterOptionsRepository,
    FilterOptionsRepository,
)
from .search import MAX_TERM_LENGTH, Search
from .sorting import MECHANISMS, RATING, CharitySort
from .state import MAX_PAGE_SIZE, PageState, page_count

logger = logging.getLogger(__name__)

# The charity fields a save may change. `is_visible` stays out: it changes only
# through publish/hide, so a caller cannot flip visibility by passing it here.
EDITABLE_FIELDS = ("name", "tagline", "description", "image")

# Fields whose "absent" value is NULL, not "" (D-013, audit D5). A form submits
# an empty string for a cleared box, and storing it would give one meaning two
# encodings, so both entry points normalise before the row is written.
NULLABLE_FIELDS = ("tagline", "description", "image")

IMAGE_SCHEMES = ("http", "https")


def validate_image(value: str | None) -> str | None:
    """Return an image value the card can render, or refuse it (audit B8).

    Two shapes are allowed: a repo-relative path under `static/` (what D-043's
    seed writes) and an absolute http(s) URL on a host listed in
    `settings.CHARITY_IMAGE_HOSTS`. Anything else is refused at write time, so
    the template never has to guess and a card never loads an arbitrary
    third-party image or a path that escapes `static/`.
    """
    if value is None:
        return None
    value = value.strip()
    if not value:
        return None
    parts = urlsplit(value)
    if parts.scheme:
        if parts.scheme.lower() not in IMAGE_SCHEMES or not parts.netloc:
            raise ValueError(f"Charity image must be an http(s) URL or a static path: {value!r}")
        if not _image_host_allowed(parts.hostname or ""):
            raise ValueError(
                f"Charity image host {parts.hostname!r} is not in CHARITY_IMAGE_HOSTS: {value!r}"
            )
        return value
    if value.startswith(("/", "\\")) or ".." in value.split("/"):
        raise ValueError(f"Charity image must not leave static/: {value!r}")
    if ":" in value:
        raise ValueError(f"Charity image is neither a URL nor a path: {value!r}")
    return value


def _image_host_allowed(hostname: str) -> bool:
    """Whether `hostname` is on the configured image allowlist.

    An entry starting with "." allows any subdomain (".example.com"). An empty
    list allows no external image at all, which is the safe default.
    """
    hostname = hostname.lower()
    hosts = [host.lower() for host in getattr(settings, "CHARITY_IMAGE_HOSTS", ())]
    return any(
        hostname == host or (host.startswith(".") and hostname.endswith(host)) for host in hosts
    )


def _clean_value(field: str, value):
    """Normalise one field value at the entry point: trim, and "" becomes NULL."""
    if isinstance(value, str):
        value = value.strip()
        if field in NULLABLE_FIELDS and not value:
            return None
    if field == "image":
        return validate_image(value)
    return value


def publish_charity(charity_id, by_user_id=None):
    """Make a charity visible to the public. Approvals calls this once a charity is approved."""
    _set_visible(charity_id, True, by_user_id)


def hide_charity(charity_id, by_user_id=None):
    """Hide a charity from the public, for example to review it again after many reports."""
    _set_visible(charity_id, False, by_user_id)


def update_charity(charity_id, by_user_id=None, **changes):
    """Save field changes to a charity, recording one `charity_updated` EVENT.

    Every save of a charity goes through here or `_set_visible` (D-052), so the
    "most recently updated" order and §5.2.21's derived date cannot go stale.
    Only `EDITABLE_FIELDS` are accepted; anything else is a programming error,
    not a value to ignore. A call that changes nothing writes nothing and
    records no event (D-041's rule for an unchanged state).
    """
    unknown = set(changes) - set(EDITABLE_FIELDS)
    if unknown:
        logger.error(
            "update_charity refused for charity %s: unknown fields %s", charity_id, sorted(unknown)
        )
        raise ValueError(f"Not an editable charity field: {', '.join(sorted(unknown))}")
    changes = {field: _clean_value(field, value) for field, value in changes.items()}
    with transaction.atomic():
        charity = Charity.objects.select_for_update().filter(pk=charity_id).first()
        if charity is None:
            raise Charity.DoesNotExist(f"No charity with id {charity_id}")
        changed = [field for field, value in changes.items() if getattr(charity, field) != value]
        if not changed:
            return
        for field in changed:
            setattr(charity, field, changes[field])
        charity.save(update_fields=changed)
        # Every change to a charity is recorded as a charity_updated EVENT (§6.1, D-039).
        events.record_event(charity_id, "charity_updated", user_id=by_user_id)


def _set_visible(charity_id, visible, by_user_id):
    with transaction.atomic():
        charity = Charity.objects.select_for_update().filter(pk=charity_id).first()
        if charity is None:
            raise Charity.DoesNotExist(f"No charity with id {charity_id}")
        if charity.is_visible == visible:
            return  # Already in that state: no change, so no event (D-041).
        charity.is_visible = visible
        charity.save(update_fields=["is_visible"])
        # Every change to a charity is recorded as a charity_updated EVENT (§6.1, D-039).
        events.record_event(charity_id, "charity_updated", user_id=by_user_id)


# --- Listing -----------------------------------------------------------------
# The rules below are the listing's: filters, order, page clamping, page sizes.
# They know nothing about where the rows come from; the repository is injected.


@dataclass(frozen=True)
class Page:
    """One page of results, plus the state and the links needed to move around it.

    The search, the filters and the order belong to the result set, not to one
    page: every link the page builds repeats all three, or moving to page 2 would
    silently drop a filter. That whole address is `Page.state` — one value,
    instead of the three pair-bundles this class used to concatenate by hand
    (audit S1, S7; D-068).
    """

    items: tuple[CharityCard, ...]
    total: int
    state: PageState = PageState()

    @property
    def number(self) -> int:
        """Which page of the result set this is, already clamped to a real one."""
        return self.state.page

    @property
    def page_size(self) -> int:
        return self.state.page_size

    @property
    def sort(self) -> CharitySort:
        return self.state.sort

    @property
    def page_count(self) -> int:
        return page_count(self.total, self.page_size)

    @property
    def has_previous(self) -> bool:
        return self.number > 1

    @property
    def has_next(self) -> bool:
        return self.number < self.page_count

    def query(self, number: int) -> str:
        """Query string for another page of this same result set."""
        return self.state.query_string(page=number, page_size=min(self.page_size, MAX_PAGE_SIZE))

    @property
    def previous_query(self) -> str:
        return self.query(self.number - 1)

    @property
    def next_query(self) -> str:
        return self.query(self.number + 1)

    @property
    def can_jump_to_first(self) -> bool:
        """Whether the first page is far enough to warrant a jump link (P5)."""
        return self.number > 3

    @property
    def can_jump_to_last(self) -> bool:
        """Whether the last page is far enough to warrant a jump link (P5)."""
        return self.page_count - self.number > 2

    @property
    def first_query(self) -> str:
        """The first page of this same result set, for a jump link (audit P5)."""
        return self.query(1)

    @property
    def last_query(self) -> str:
        """The last page of this same result set, for a jump link (audit P5)."""
        return self.query(self.page_count)

    @property
    def clear_filters_query(self) -> str:
        """The page with its size, search and order kept, but no filters (§6.2.4)."""
        return self.state.replaced(filters=CharityFilters()).query_string(page_size=self.page_size)

    def numbers(self, window: int = 2) -> list[tuple[int, str]]:
        """(page number, query string) pairs to render as links."""
        first = max(1, self.number - window)
        last = min(self.page_count, self.number + window)
        return [(n, self.query(n)) for n in range(first, last + 1)]


def list_charities(repository: CharityRepository, state: PageState | None = None) -> Page:
    """Return the page of charities the state describes.

    §6.2.6: the search is a term plus the advanced options that shape it, and it
    narrows the same set the filters do rather than starting a new one, so the
    two combine. §6.2.6 also shows page 1 of a search, which the view gets by not
    passing a `page` when the term changes; an explicit page in the URL is still
    honoured so a shared link keeps its whole state (UC-03). §6.2.5's sort change
    and §6.2.4's filter change work the same way.
    """
    state = state or PageState()
    # One query answers the page and its total (see `page_and_count`), so a row
    # inserted between two statements cannot make a charity repeat or vanish
    # across a page boundary (audit B3).
    items, total = repository.page_and_count(
        offset=(state.page - 1) * state.page_size,
        limit=state.page_size,
        filters=state.filters,
        sort=state.sort,
        search=state.search,
    )
    count = page_count(total, state.page_size)
    if state.page > count:
        # The requested page was past the end: the state is answered with the last
        # real page. The cards and the total are then read again together, so the
        # number above the list belongs to the rows under it even when rows changed
        # between the two reads (issue #71).
        state = state.with_page(count)
        if total:
            items, total = repository.page_and_count(
                offset=(count - 1) * state.page_size,
                limit=state.page_size,
                filters=state.filters,
                sort=state.sort,
                search=state.search,
            )
    return Page(items=items, total=total, state=state)


# --- Charity page ------------------------------------------------------------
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

    Every account is a member (D-074). Validate here as well as on the form,
    since callers of this service do not necessarily use the web form.
    """
    if not user.is_authenticated:
        raise PermissionDenied
    if isinstance(rating, bool) or not isinstance(rating, int) or not 1 <= rating <= 5:
        raise ValidationError("Choose a rating from 1 to 5.")
    Review.objects.update_or_create(
        author=user, charity_id=charity_id, defaults={"rating": rating, "body": body or ""}
    )


# --- Lookups for other apps ---------------------------------------------------
# Small reads other apps need without a whole listing page: support's report form
# picks a charity by name (D-072). They return `CharityChoice`, never a model row.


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


def get_charity_choices(charity_ids) -> dict[int, CharityChoice]:
    """Id and name for each existing charity among `charity_ids`, keyed by id."""
    ids = {int(i) for i in charity_ids if i is not None}
    if not ids:
        return {}
    rows = Charity.objects.filter(pk__in=ids).only("id", "name")
    return {row.id: CharityChoice(id=row.id, name=row.name) for row in rows}


# --- Filter sidebar ----------------------------------------------------------
# The sidebar is data: a `FilterForm` holds the groups with their options, so the
# template can render checkboxes and number inputs without knowing which group
# repeats or what the parameter is called. The option lists are read through the
# repository so the view could swap the source without changing this function.


def list_domains(repository: FilterOptionsRepository) -> tuple[DomainOption, ...]:
    """The Domain filter group's choices (§5.2.11)."""
    return repository.domains()


def list_locations(repository: FilterOptionsRepository) -> tuple[LocationOption, ...]:
    """The Location filter group's choices (§5.2.10, D-045)."""
    return repository.locations()


def list_rabbis(repository) -> tuple[RabbiOption, ...]:
    """The Haskamos filter group's choices (§6.1, D-045)."""
    return repository.rabbis()


def filter_form(
    filters: CharityFilters,
    options: dict[str, tuple],
    requested: dict[str, int | None] | None = None,
    dropped: dict[str, tuple[int, ...]] | None = None,
) -> FilterForm:
    """Assemble the sidebar from the chosen filters and the option lists.

    `dropped` holds the ticked ids that named no row: the sidebar says so instead
    of quietly answering a different question than the reader asked (issue #64).
    """
    return FilterForm(
        filters=filters,
        groups=sidebar_groups(filters, options, requested or {}),
        dropped_note=dropped_note(dropped or {}),
    )


# --- Lookups for the chatbot ---------------------------------------------------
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
    return tuple(o.id for o in options if wanted in getattr(o, "label", o.name).lower())


def search_charities(
    term: str = "",
    *,
    domain: str = "",
    location: str = "",
    sort: str = RATING.value,
    limit: int | None = None,
) -> tuple[CharityCard, ...]:
    """Up to `limit` charities matching a name, a domain and a location, best first.

    `domain` and `location` are matched by name, case-insensitively, against the
    filter options; one that matches no option yields no charities rather than
    being ignored. `sort` is a §6.2.5 mechanism value; an unknown one means
    highest rated. Nothing asked for at all returns nothing, so a caller with an
    empty box never dumps the table (§6.2.9.6).
    """
    term = " ".join((term or "").split())
    if len(term) > MAX_TERM_LENGTH:
        return ()
    options = DjangoFilterOptionsRepository()
    domains = _matching_ids(options.domains(), domain)
    locations = _matching_ids(options.locations(), location)
    if domains == () or locations == ():
        return ()
    if not term and not domains and not locations:
        return ()
    mechanism = next((m for m in MECHANISMS if m.value == sort), RATING)
    wanted = MAX_SEARCH_RESULTS if limit is None else max(1, min(limit, MAX_SEARCH_RESULTS))
    # Only approved charities, like the listing (D-YOSEF-published-only).
    return DjangoCharityRepository().page(
        offset=0,
        limit=wanted,
        filters=CharityFilters(domains=domains or (), locations=locations or ()),
        sort=CharitySort(mechanism, mechanism.descending_by_default),
        search=Search(term=term),
    )


def get_charity(charity_id) -> CharityPage | None:
    """One charity in full, as its page shows it, or None."""
    try:
        charity_id = int(charity_id)
    except (TypeError, ValueError):
        return None
    return DjangoCharityRepository().detail(charity_id)


def domain_names() -> tuple[str, ...]:
    """Every domain's name, as the Domain filter offers them."""
    return tuple(o.name for o in DjangoFilterOptionsRepository().domains())


@dataclass(frozen=True)
class RecommendationCharity:
    """The public fields and classification needed by recommendations."""

    id: int
    name: str
    tagline: str | None
    is_visible: bool
    domain_ids: frozenset[int]
    location_ids: frozenset[int]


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


# --- Haskamos ----------------------------------------------------------------
# §6.2.9: a rabbi writes one haskama per charity and edits it in place (UC-06).
# Only an approved rabbi may write one; the role comes from accounts (D-006).

HASKAMA_VERDICTS = tuple(Haskama.Verdict.choices)
HASKAMA_IMPORTANCE_RANGE = (1, 10)  # SRS 2.3.6, the table's check constraint.


class HaskamaOutcome(enum.Enum):
    CREATED = "created"
    UPDATED = "updated"
    NOT_A_RABBI = "not_a_rabbi"
    NO_SUCH_CHARITY = "no_such_charity"


def _own_haskama(haskama: Haskama) -> OwnHaskama:
    return OwnHaskama(
        charity_id=haskama.charity_id,
        charity_name=haskama.charity.name,
        verdict=haskama.verdict,
        importance=haskama.importance,
        body=haskama.body or "",
        updated=haskama.updated,
    )


def get_haskama(user_id, charity_id) -> OwnHaskama | None:
    """This rabbi's haskama for this charity, or None (§6.2.9.5).

    Looked up by the pair, never by a haskama id, so a caller can only ever
    reach the haskama the given user wrote.
    """
    haskama = (
        Haskama.objects.select_related("charity")
        .filter(rabbi_user_id=user_id, charity_id=charity_id)
        .first()
    )
    return _own_haskama(haskama) if haskama else None


def list_own_haskamas(user_id) -> tuple[OwnHaskama, ...]:
    """Every haskama this rabbi wrote, most recently changed first, for his dashboard."""
    rows = (
        Haskama.objects.select_related("charity")
        .filter(rabbi_user_id=user_id)
        .order_by("-updated", "-id")
    )
    return tuple(_own_haskama(haskama) for haskama in rows)


def get_charity_name(charity_id) -> str | None:
    """A charity's name, hidden or not, or None when no row has that id. For admin screens."""
    return Charity.objects.filter(pk=charity_id).values_list("name", flat=True).first()


def get_published_charity_name(charity_id) -> str | None:
    """A published charity's name, or None. For what a non-admin sees (D-YOSEF-published-only)."""
    return (
        Charity.objects.filter(pk=charity_id, is_visible=True)
        .values_list("name", flat=True)
        .first()
    )


def _check_haskama_values(verdict, importance) -> None:
    if verdict not in Haskama.Verdict.values:
        raise ValueError(f"Not a haskama verdict: {verdict!r}")
    low, high = HASKAMA_IMPORTANCE_RANGE
    if importance is not None and not (isinstance(importance, int) and low <= importance <= high):
        raise ValueError(f"Haskama importance must be {low}-{high} or empty: {importance!r}")


def save_haskama(user_id, charity_id, verdict, importance=None, body=None) -> HaskamaOutcome:
    """Write this rabbi's haskama for a charity, or change the one he already wrote.

    Every check runs before the write, cheapest first: the values (no query),
    the role, then the charity. A value a form should already have refused is a
    programming error and raises ValueError; a caller who is not a rabbi, or a
    charity that is gone, is an outcome the caller turns into a 404.
    """
    _check_haskama_values(verdict, importance)
    body = (body or "").strip() or None  # "" and NULL would be two encodings (D-056).
    if not accounts.is_rabbi(user_id):
        return HaskamaOutcome.NOT_A_RABBI
    if not Charity.objects.filter(pk=charity_id, is_visible=True).exists():
        return HaskamaOutcome.NO_SUCH_CHARITY
    # The (rabbi, charity) unique constraint makes this one row per pair even
    # when two submits race: update_or_create retries the lookup on conflict.
    _, created = Haskama.objects.update_or_create(
        rabbi_user_id=user_id,
        charity_id=charity_id,
        defaults={"verdict": verdict, "importance": importance, "body": body},
    )
    return HaskamaOutcome.CREATED if created else HaskamaOutcome.UPDATED


# --- Charity addition (§6.2.14, D-YOSEF-charity-addition) -------------------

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


# --- Charity edits (§6.2.15, D-YOSEF-charity-edit) ---------------------------

# The fields an edit request may change, as EDIT_REQUEST.field names them.
EDIT_FIELDS = ("name", "tagline", "description", *LINK_KINDS)


def can_edit(user, charity_id) -> bool:
    """§6.2.15.5 has_permission_to_edit: an admin, or an owner of this published charity.

    A hidden charity can't be edited by anyone here: its page doesn't exist yet.
    """
    if not user.is_authenticated:
        return False
    if not Charity.objects.filter(pk=charity_id, is_visible=True).exists():
        return False
    return user.is_admin or charity_id in accounts.owned_charity_ids(user.id)


def edit_values(charity_id) -> dict[str, str] | None:
    """The current value of every editable field ("" when empty), or None if not published."""
    charity = Charity.objects.filter(pk=charity_id, is_visible=True).first()
    if charity is None:
        return None
    values = {field: getattr(charity, field) or "" for field in ("name", "tagline", "description")}
    links = dict(Link.objects.filter(charity=charity).values_list("kind", "url"))
    values.update({kind: links.get(kind, "") for kind in LINK_KINDS})
    return values


def apply_charity_edit(charity_id, field, new_value, by_user_id=None) -> None:
    """Save one approved edit (§6.1). An empty value clears the field or removes the link."""
    if field not in EDIT_FIELDS:
        raise ValueError(f"Not an editable charity field: {field}")
    if field not in LINK_KINDS:
        update_charity(charity_id, by_user_id, **{field: new_value})
        return
    url = (new_value or "").strip()
    with transaction.atomic():
        charity = Charity.objects.select_for_update().filter(pk=charity_id).first()
        if charity is None:
            raise Charity.DoesNotExist(f"No charity with id {charity_id}")
        link = Link.objects.filter(charity=charity, kind=field).first()
        if (link.url if link else "") == url:
            return  # Nothing changes, so no event (D-041).
        if not url:
            link.delete()
        elif link is None:
            Link.objects.create(charity=charity, kind=field, url=url)
        else:
            link.url = url
            link.save(update_fields=["url"])
        # Every change to a charity is recorded as a charity_updated EVENT (D-052).
        events.record_event(charity_id, "charity_updated", user_id=by_user_id)
