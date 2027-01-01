"""The dashboards: one module per role, and the router that picks one (D-101)."""

from .admin import (
    admin_dashboard_view,
)
from .member import (
    clear_history,
    dashboard,
    hide,
    member_required,
    reject,
)
from .owner import (
    _owned_ids,
    _totals,
    owner_charity_view,
    owner_dashboard_view,
)
from .rabbi import (
    FROM_CHARITY,
    _require_rabbi,
    rabbi_dashboard_view,
    rabbi_haskama_view,
)
from .router import (
    dashboard_view,
)
from .supporter import (
    _supporter_only,
    supporter_dashboard_view,
    supporter_logs_view,
)

__all__ = [
    "FROM_CHARITY",
    "_owned_ids",
    "_require_rabbi",
    "_supporter_only",
    "_totals",
    "admin_dashboard_view",
    "clear_history",
    "dashboard",
    "dashboard_view",
    "hide",
    "member_required",
    "owner_charity_view",
    "owner_dashboard_view",
    "rabbi_dashboard_view",
    "rabbi_haskama_view",
    "reject",
    "supporter_dashboard_view",
    "supporter_logs_view",
]
