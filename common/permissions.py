"""One answer for an admin-only page (AQ3).

Three views used to decide "who may enter" in three ways: the ticket queue sent
a visitor to log in and refused a signed-in non-admin with 403, while the
approval queue and the admin dashboard answered 404 to both. A visitor typing an
admin address learned that the page existed, only from the one app that said so.

The rule here is the one the approval queue already gave a reason for: an admin
page answers 404 to anyone who is not an admin, visitor or signed-in, so its
address says nothing until the role is held.
"""

from django.http import Http404


def require_admin(request) -> None:
    """Raise 404 unless the request's user is a MaaserMart admin."""
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        raise Http404
    if not getattr(user, "is_admin", False):
        raise Http404
