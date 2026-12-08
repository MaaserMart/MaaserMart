"""The accounts pages — signup pages."""

from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from apps.accounts import signup
from apps.accounts.login import redirect_after_login
from apps.accounts.services import (
    CHARITY_OWNER,
    RABBI,
    grant_member_role,
    is_member,
)
from common.verification import CODE_LENGTH, CODE_LIFETIME_SECONDS, MAX_CODE_TRIES

SIGNUP_MESSAGES = {
    signup.SignupResult.RATE_LIMITED: "Too many tries from your connection. Try again later.",
    signup.SignupResult.TOO_MANY_EMAILS: (
        "We've sent this address 3 codes in the last hour. Wait a little and try again."
    ),
    signup.SignupResult.EXPIRED: "That code has expired. Send a new one.",
    signup.SignupResult.WRONG_CODE: "That code isn't right.",
    signup.SignupResult.OUT_OF_TRIES: "Too many wrong codes. Start again.",
    signup.SignupResult.TAKEN: (
        "Someone took that username or email while your code was on its way. Start again."
    ),
}


def _next(request):
    return request.POST.get("next") or request.GET.get("next", "")


SIGNUP_PAGES = {
    "member": (signup.SignupForm, "accounts/signup.html"),
    "rabbi": (signup.SignupForm, "accounts/rabbi_signup.html"),
    "owner": (signup.SignupForm, "accounts/owner_signup.html"),
}


APPLICATION_PAGES = {
    "rabbi": "accounts:rabbi_application",
    "owner": "accounts:owner_application",
}


APPLIED_ROLES = {"rabbi": RABBI, "charity owner": CHARITY_OWNER}


PAGE_ROLES = {"member": "member", "rabbi": "rabbi", "owner": "charity_owner"}


APPLIED_ROLES_INVERSE = {"rabbi": "rabbi", "owner": "charity_owner"}


APPLICATION_URL_NAMES = {
    "rabbi": "accounts:rabbi_application",
    "charity_owner": "accounts:owner_application",
}


def _signup_page(request, kind):
    if request.user.is_authenticated:
        # Already has an account: signing up again isn't a path (D-033). A member
        # applies from it instead (D-YOSEF-stacked-roles).
        if kind in APPLICATION_PAGES:
            return redirect(APPLICATION_PAGES[kind])
        return redirect(redirect_after_login(request, request.user))
    form_class, template = SIGNUP_PAGES[kind]
    form = form_class(request.POST or None)
    context = {
        "form": form,
        "next": _next(request),
        # The other roles, so one signup can ask for several at once (D-100).
        "also_choices": [
            (value, label)
            for value, label in form.fields["also"].choices
            if value != (APPLIED_ROLES_INVERSE.get(kind) or "member")
        ],
        "also_selected": request.POST.getlist("also"),
    }
    if request.method == "POST":
        # The page's own role, named the way the role table names it: the owner page
        # signs up for `charity_owner`, not `owner` (D-100).
        applying_for = PAGE_ROLES[kind]
        result = signup.start_signup(
            request, form, next_url=_next(request), applying_for=applying_for
        )
        if result is signup.SignupResult.CODE_SENT:
            return redirect("accounts:signup_verify")
        context["error"] = SIGNUP_MESSAGES.get(result)
        status = 429 if result is signup.SignupResult.RATE_LIMITED else 200
        return render(request, template, context, status=status)
    return render(request, template, context)


def signup_choice_view(request):
    """§6.2.2's signup landing: choose member, charity owner or rabbi.

    A signed-in account is not creating an account, so it goes to the page that
    adds a role to the one it has.
    """
    if request.user.is_authenticated:
        return redirect("accounts:apply")
    return render(request, "accounts/signup_choice.html")


@require_http_methods(["GET", "POST"])
def signup_view(request):
    """Member signup, or a signed-in user adding the member role (§6.2.2).

    A signed-in rabbi or owner may become a member too: one account may hold
    several roles (§2.4), but no role grants another (D-YOSEF-roles-separate).
    Their details are already known, so no email or code is asked.
    """
    if request.user.is_authenticated:
        if is_member(request.user.id):
            return redirect(redirect_after_login(request, request.user))
        if request.method == "POST":
            grant_member_role(request.user.id)
            return redirect("dashboards:member")
        return render(request, "accounts/add_member.html")
    return _signup_page(request, "member")


@require_http_methods(["GET", "POST"])
def rabbi_signup_view(request):
    return _signup_page(request, "rabbi")


@require_http_methods(["GET", "POST"])
def owner_signup_view(request):
    return _signup_page(request, "owner")


@require_http_methods(["GET", "POST"])
def signup_verify_view(request):
    pending = signup.pending_signup(request)
    if pending is None:
        if request.user.is_authenticated:
            return redirect(redirect_after_login(request, request.user))
        return redirect("accounts:signup")
    error = None
    notice = None
    status = 200
    if request.method == "POST":
        if "resend" in request.POST:
            result = signup.resend_code(request)
            notice = "We sent a new code." if result is signup.SignupResult.CODE_SENT else None
            error = SIGNUP_MESSAGES.get(result)
        else:
            result, user = signup.verify_signup(request, request.POST.get("code", ""))
            if result is signup.SignupResult.OK:
                return redirect(redirect_after_login(request, user))
            if result is signup.SignupResult.APPLICANT:
                return redirect(_next_application_url(request))
            if result is signup.SignupResult.RATE_LIMITED:
                status = 429
            if result in (signup.SignupResult.OUT_OF_TRIES, signup.SignupResult.TAKEN):
                kind = pending.get("applying_for") or "member"
                form_class, template = SIGNUP_PAGES[kind]
                form = form_class(initial={"username": pending["username"]})
                context = {"form": form, "error": SIGNUP_MESSAGES[result], "next": pending["next"]}
                return render(request, template, context)
            error = SIGNUP_MESSAGES.get(result)
    context = {
        "email": signup.masked_email(pending["email"]),
        "next": pending["next"],
        "error": error,
        "notice": notice,
        "tries_left": signup.tries_left(request),
        "code_length": CODE_LENGTH,
        "code_lifetime_minutes": CODE_LIFETIME_SECONDS // 60,
        "max_tries": MAX_CODE_TRIES,
    }
    return render(request, "accounts/signup_verify.html", context, status=status)


def _next_application_url(request):
    """The application page this signup owes next, or the pending page when none is left.

    One signup may ask for several roles (D-100); they run in a fixed order, one page
    each, and the queue lives in the session so a closed tab resumes where it stopped.
    """
    role = signup.next_application(request)
    if role is None:
        return reverse("accounts:pending")
    return reverse(APPLICATION_URL_NAMES[role])
