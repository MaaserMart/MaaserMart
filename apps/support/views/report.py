"""The support pages — report."""

from __future__ import annotations

from django.http import HttpRequest, HttpResponse
from django.shortcuts import render

from apps.charities import services as charities
from apps.support.services import (
    TicketError,
    submit_report,
)

from .help import _context, _guest_step, _submitter


def report_page(request: HttpRequest) -> HttpResponse:
    """Report a charity to the site's admins (FR 19).

    `?charity=<id>` (the charity page's "Report this charity" link) arrives with
    the charity chosen; otherwise the visitor searches by name and picks one.
    """
    data = request.POST if request.method == "POST" else request.GET
    charity = charities.get_charity_choice(data.get("charity"))
    query = data.get("q", "").strip()
    notice = error = None
    if request.method == "POST":
        action = request.POST.get("action", "submit")
        if action == "search":
            charity = None
        elif action in ("send_code", "verify") and not request.user.is_authenticated:
            notice, error = _guest_step(request, action)
        elif charity is None:
            error = "Choose the charity you are reporting."
        else:
            try:
                submit_report(request.POST.get("body", ""), charity.id, **_submitter(request))
            except TicketError as exc:
                error = str(exc)
            else:
                return render(request, "support/sent.html", {"kind": "report", "charity": charity})
    matches = charities.find_charities_by_name(query) if query and charity is None else ()
    return render(
        request,
        "support/report.html",
        _context(
            request,
            notice=notice,
            error=error,
            charity=charity,
            query=query,
            matches=matches,
        ),
    )
