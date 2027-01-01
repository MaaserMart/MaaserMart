"""The filter sidebar: the groups and their option lists (D-045)."""

from ..contracts import DomainOption, LocationOption, RabbiOption
from ..filters import CharityFilters, FilterForm, dropped_note, sidebar_groups
from ..repositories import FilterOptionsRepository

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
