"""The listing: one page of charities, narrowed, searched and ordered (§6.2.4-§6.2.6)."""

from dataclasses import dataclass

from ..contracts import CharityCard
from ..filters import CharityFilters
from ..repositories import CharityRepository
from ..sorting import CharitySort
from ..state import MAX_PAGE_SIZE, PageState, page_count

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
