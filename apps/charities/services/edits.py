"""Editing a charity, one approved field at a time (§6.2.15)."""

from django.db import transaction

from apps.accounts import services as accounts
from apps.events import services as events

from ..models import Charity, Link
from .addition import LINK_KINDS
from .writes import update_charity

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
