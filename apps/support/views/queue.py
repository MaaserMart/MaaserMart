"""The support pages — queue."""

from __future__ import annotations

from django.contrib import messages
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from apps.support.services import (
    CLOSE,
    MAX_BODY_LENGTH,
    QUEUE_PAGE_SIZE,
    TicketError,
    count_open_tickets,
    get_tickets,
    resolve_ticket,
)
from common.permissions import require_admin


def ticket_queue(request: HttpRequest) -> HttpResponse:
    """Open tickets, a page at a time, with a reply box and a close button on each (§7.3)."""
    require_admin(request)
    return _render_queue(request)


@require_POST
def resolve(request: HttpRequest, ticket_id: int) -> HttpResponse:
    """Reply to or close one ticket, then return to the queue."""
    require_admin(request)
    action = request.POST.get("action", "")
    text = request.POST.get("text", "")
    try:
        resolve_ticket(ticket_id, request.user.id, text, action)
    except TicketError as exc:
        return _render_queue(request, failed=(ticket_id, str(exc), text), status=400)
    done = "closed" if action == CLOSE else "answered"
    messages.success(request, f"Ticket {ticket_id} {done}.")
    return redirect("support_admin:tickets")


def _requested_page(request: HttpRequest) -> int:
    """The page the admin asked for, never below one (issue #34)."""
    try:
        return max(1, int(request.GET.get("page", "1")))
    except (TypeError, ValueError):
        return 1


def _render_queue(request: HttpRequest, failed=None, status=200) -> HttpResponse:
    failed_id, error, draft = failed or (None, None, "")
    total = count_open_tickets()
    page_count = max(1, -(-total // QUEUE_PAGE_SIZE))
    page = min(_requested_page(request), page_count)
    return render(
        request,
        "support/ticket_queue.html",
        {
            "tickets": get_tickets((page - 1) * QUEUE_PAGE_SIZE, QUEUE_PAGE_SIZE),
            "page": page,
            "page_count": page_count,
            "total": total,
            "failed_id": failed_id,
            "error": error,
            "draft": draft,
            "max_body_length": MAX_BODY_LENGTH,
        },
        status=status,
    )
