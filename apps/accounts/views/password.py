"""The accounts pages — password."""

from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from apps.accounts import password_reset


@require_http_methods(["GET", "POST"])
def password_reset_view(request):
    """Ask for a reset link by email (SRS FR 14-16). The answer never reveals an account."""
    error = None
    status = 200
    if request.method == "POST":
        email = request.POST.get("email", "").strip()
        try:
            validate_email(email)
        except ValidationError:
            error = "Enter a valid email address."
            status = 400
        else:
            outcome = password_reset.request_reset(request, email)
            if outcome is password_reset.ResetOutcome.RATE_LIMITED:
                error = "Too many reset requests from your connection. Try again later."
                status = 429
            else:
                return redirect("accounts:password_reset_done")
    return render(request, "accounts/password_reset.html", {"error": error}, status=status)


@require_http_methods(["GET", "POST"])
def password_reset_confirm_view(request, uidb64, token):
    """Choose a new password from a reset link. A used or bad link is refused."""
    user = password_reset.user_from_token(uidb64, token)
    if user is None:
        return render(
            request, "accounts/password_reset_confirm.html", {"invalid": True}, status=400
        )
    error = None
    if request.method == "POST":
        try:
            password_reset.set_password(
                user, request.POST.get("password", ""), request.POST.get("confirm", "")
            )
        except password_reset.PasswordError as exc:
            error = str(exc)
        else:
            return redirect(f"{reverse('accounts:login')}?reset=done")
    return render(
        request,
        "accounts/password_reset_confirm.html",
        {"invalid": False, "error": error, "uidb64": uidb64, "token": token},
        status=400 if error else 200,
    )


def password_reset_done_view(request):
    """The same page whether or not the address has an account (no enumeration)."""
    return render(request, "accounts/password_reset_done.html")
