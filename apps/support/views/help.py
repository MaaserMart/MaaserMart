"""The support pages — help."""

from __future__ import annotations

from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.views.decorators.http import require_http_methods

from apps.support import verification
from apps.support.services import (
    MAX_BODY_LENGTH,
    TicketError,
    submit_help,
)
from common.clients import client_network


def _guest_step(request: HttpRequest, action: str) -> tuple[str | None, str | None]:
    """Run a guest's send-code or verify step. Returns (notice, error)."""
    network = client_network(request)
    if action == "send_code":
        email = request.POST.get("email", "").strip()
        try:
            validate_email(email)
        except ValidationError:
            return None, "Enter a valid email address."
        result = verification.start(request.session, email, network)
    else:
        result = verification.confirm(request.session, request.POST.get("code", ""), network)
    return (result.message, None) if result.ok else (None, result.message)


def _submitter(request: HttpRequest) -> dict:
    """Who files the ticket: the account, or the guest's verified address."""
    if request.user.is_authenticated:
        # The reply goes to the account's address as it is now (D-073).
        if not request.user.email:
            raise TicketError("Your account has no email address for the reply.")
        return {"user_id": request.user.id, "email": request.user.email}
    email = verification.verified_email(request.session)
    if not email:
        raise TicketError("Verify your email address first.")
    return {"email": email}


def _context(request: HttpRequest, **extra) -> dict:
    guest = not request.user.is_authenticated
    return {
        "guest": guest,
        "verified_email": verification.verified_email(request.session) if guest else None,
        "pending_email": verification.pending_email(request.session) if guest else None,
        "body": request.POST.get("body", ""),
        "max_body_length": MAX_BODY_LENGTH,
        # The consent box is drawn only on the help form; keeping its state makes a
        # failed submit cost nothing (D-090).
        "allow_logs": request.POST.get("allow_logs") == "on",
        **extra,
    }


@require_http_methods(["GET", "POST"])
def help_page(request: HttpRequest) -> HttpResponse:
    """Ask the site's admins for help (FR 18).

    The form posts back to this page, so GET and POST are the only methods it
    serves; PUT, PATCH and DELETE used to reach the submit branch as well (C6).
    """
    notice = error = None
    if request.method == "POST":
        action = request.POST.get("action", "submit")
        if action in ("send_code", "verify") and not request.user.is_authenticated:
            notice, error = _guest_step(request, action)
        else:
            try:
                submit_help(
                    request.POST.get("body", ""),
                    allow_logs=request.POST.get("allow_logs") == "on",
                    **_submitter(request),
                )
            except TicketError as exc:
                error = str(exc)
            else:
                return render(request, "support/sent.html", {"kind": "help"})
    return render(request, "support/help.html", _context(request, notice=notice, error=error))
