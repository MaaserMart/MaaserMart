"""The role dashboards — supporter."""

from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET, require_http_methods

from apps.accounts import services as accounts
from apps.support import services as support

# `?from=charity` sends the rabbi back to the charity page after saving. A
# fixed word, never a URL, so it cannot be turned into an open redirect.


def _supporter_only(request):
    """A technical supporter or an admin; anyone else gets a 404 (SRS 2.4, D-089)."""
    if request.user.is_authenticated and (
        request.user.is_admin or accounts.is_technical_supporter(request.user.id)
    ):
        return
    raise Http404


@require_http_methods(["GET", "POST"])
def supporter_dashboard_view(request):
    """A technical supporter's read-only view of help tickets (§6.3.4, SRS 2.4).

    A ticket carries the submitter's answer to the log question (D-090): without
    approval the page lists it without its text and offers no reply, because
    replying means reading what was not approved. An admin may open this page
    too and sees every ticket, as an admin may do everything (SRS 2.4).
    """
    _supporter_only(request)
    error = None
    if request.method == "POST":
        try:
            ticket_id = int(request.POST.get("ticket_id", ""))
        except ValueError:
            raise Http404 from None
        if not request.user.is_admin and not support.help_ticket_approved(ticket_id):
            # Nothing to answer: the submitter did not approve a supporter reading it.
            raise Http404
        try:
            support.resolve_ticket(
                ticket_id,
                request.user.id,
                request.POST.get("text", ""),
                support.RESPOND,
            )
        except support.TicketError as exc:
            error = str(exc)
        else:
            messages.success(request, f"Ticket {ticket_id} answered.")
            return redirect("dashboards:technical_supporter")
    return render(
        request,
        "dashboards/supporter.html",
        {
            "tickets": support.get_help_tickets(show_unapproved=request.user.is_admin),
            "admin_view": request.user.is_admin,
            "error": error,
            "max_body_length": support.MAX_BODY_LENGTH,
        },
    )


@require_GET
def supporter_logs_view(request, ticket_id):
    """One help ticket's record, readable because its submitter approved (D-090).

    Without approval the address is a 404, exactly like a ticket that does not
    exist, so a supporter cannot tell the two apart. An admin sees it either way.
    """
    _supporter_only(request)
    log = support.get_ticket_logs(ticket_id, request.user.id, is_admin=request.user.is_admin)
    if log is None or not (log.approved or request.user.is_admin):
        raise Http404
    return render(request, "dashboards/supporter_logs.html", {"log": log})
