"""The maaser tool pages — guard."""

from __future__ import annotations

import functools

from django.contrib.auth.decorators import login_required
from django.http import Http404

from apps.accounts import services as accounts

# Each ledger page's type, URL name and wording.


def member_required(view):
    """Log in first; then 404 for a signed-in account without the member role."""

    @login_required
    @functools.wraps(view)
    def wrapped(request, *args, **kwargs):
        if not accounts.is_member(request.user.id):
            raise Http404
        return view(request, *args, **kwargs)

    return wrapped
