"""Public interface of the charities app, one module per concern (#77).

Other apps call only the functions named here, never this app's models (D-006). The
file was 787 lines serving seven different reasons to change, so it is now a package
split along the section comments it already had:

- `writes`   — publish, hide, update, and the values a charity field may hold
- `listing`  — one page of charities, narrowed, searched and ordered
- `page`     — the charity page and its reviews
- `lookups`  — the small reads other apps need (support, chatbot, dashboards)
- `sidebar`  — the filter groups and their option lists
- `haskama`  — a rabbi's endorsement
- `addition` — adding a charity, and spotting one that is already there
- `edits`    — editing a charity, one approved field at a time
- `web`      — fetching a charity's own linked page for the chatbot

The re-exports below are what `from apps.charities import services` has always
given, so no caller changed when the split landed.
"""

from .addition import LINK_KINDS, SIMILAR_LIMIT, create_charity, find_similar_charities
from .edits import EDIT_FIELDS, apply_charity_edit, can_edit, edit_values
from .haskama import (
    HASKAMA_IMPORTANCE_RANGE,
    HASKAMA_VERDICTS,
    HaskamaOutcome,
    get_charity_name,
    get_haskama,
    get_published_charity_name,
    list_own_haskamas,
    save_haskama,
)
from .listing import Page, list_charities
from .lookups import (
    CHARITY_LOOKUP_LIMIT,
    CHAT_RESULT_LIMIT,
    MAX_SEARCH_RESULTS,
    RETRIEVAL_RESULT_LIMIT,
    CharityChoice,
    CharityExcerpt,
    HistoryLink,
    RecommendationCharity,
    browse_charities,
    charity_names,
    domain_names,
    find_charities_by_name,
    get_charity,
    get_charity_choice,
    get_charity_choices,
    history_links,
    recommendation_charities,
    search_charities,
    search_charities_by_text,
)
from .page import get_charity_page, get_link_url, get_user_review, save_review
from .sidebar import filter_form, list_domains, list_locations, list_rabbis
from .stats import get_charity_stats
from .web import LinkPage, LinkReadError, read_charity_link
from .writes import (
    EDITABLE_FIELDS,
    IMAGE_SCHEMES,
    NULLABLE_FIELDS,
    hide_charity,
    publish_charity,
    update_charity,
    validate_image,
)

__all__ = [
    "CHAT_RESULT_LIMIT",
    "CHARITY_LOOKUP_LIMIT",
    "EDITABLE_FIELDS",
    "EDIT_FIELDS",
    "HASKAMA_IMPORTANCE_RANGE",
    "HASKAMA_VERDICTS",
    "IMAGE_SCHEMES",
    "LINK_KINDS",
    "MAX_SEARCH_RESULTS",
    "NULLABLE_FIELDS",
    "RETRIEVAL_RESULT_LIMIT",
    "SIMILAR_LIMIT",
    "CharityChoice",
    "CharityExcerpt",
    "HaskamaOutcome",
    "HistoryLink",
    "LinkPage",
    "LinkReadError",
    "Page",
    "RecommendationCharity",
    "apply_charity_edit",
    "browse_charities",
    "can_edit",
    "charity_names",
    "create_charity",
    "domain_names",
    "edit_values",
    "filter_form",
    "find_charities_by_name",
    "find_similar_charities",
    "get_charity",
    "get_charity_choice",
    "get_charity_choices",
    "get_charity_name",
    "get_charity_page",
    "get_charity_stats",
    "get_haskama",
    "get_link_url",
    "get_published_charity_name",
    "get_user_review",
    "hide_charity",
    "history_links",
    "list_charities",
    "list_domains",
    "list_locations",
    "list_own_haskamas",
    "list_rabbis",
    "publish_charity",
    "read_charity_link",
    "recommendation_charities",
    "save_haskama",
    "save_review",
    "search_charities",
    "search_charities_by_text",
    "update_charity",
    "validate_image",
]
