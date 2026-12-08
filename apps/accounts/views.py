"""Login, logout, signup, role requests and the dashboard chooser (§6.2.1, §6.2.2)."""

from django.conf import settings
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_POST

from apps.approvals import services as approvals
from apps.charities import services as charities
from common.verification import CODE_LENGTH, CODE_LIFETIME_SECONDS, MAX_CODE_TRIES

from . import password_reset, signup
from .forms import RabbiApplicationForm
from .login import LoginResult, attempt_login, redirect_after_login
from .models import RoleAssignment
from .routing import dashboard_url
from .services import (
    ADMIN,
    CHARITY_OWNER,
    RABBI,
    applicable_roles,
    dashboard_for,
    find_role,
    grant_member_role,
    is_member,
)

MESSAGES = {
    LoginResult.MISSING_CREDENTIALS: "Enter your username and password.",
    LoginResult.WRONG_CREDENTIALS: "Wrong username or password.",
    LoginResult.LOCKED_OUT: "Too many failed tries. This account is locked for one hour.",
    LoginResult.RATE_LIMITED: "Too many tries from your connection. Wait a minute and try again.",
}


def role_label(role):
    return "Admin" if role == ADMIN else RoleAssignment.Role(role).label


@require_http_methods(["GET", "POST"])
def login_view(request):
    if request.method == "GET" and request.user.is_authenticated:
        # Already logged in: skip the form and go where a fresh login would.
        return redirect(redirect_after_login(request, request.user))
    next_url = request.POST.get("next") or request.GET.get("next", "")
    context = {"next": next_url, "username": "", "notice": None}
    if request.GET.get("reset") == "done":
        context["notice"] = "Your password was changed. Log in with the new one."
    if request.method == "POST":
        username = request.POST.get("username", "")
        result, user = attempt_login(request, username, request.POST.get("password", ""))
        if result is LoginResult.OK:
            return redirect(redirect_after_login(request, user))
        context.update(username=username, error=MESSAGES[result])
        status = 429 if result is LoginResult.RATE_LIMITED else 200
        return render(request, "accounts/login.html", context, status=status)
    return render(request, "accounts/login.html", context)


@require_POST
def logout_view(request):
    logout(request)
    return redirect("home")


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


@login_required
def choose_dashboard_view(request):
    choices = [(role_label(role), dashboard_url(role)) for role in find_role(request.user)]
    return render(request, "accounts/choose_dashboard.html", {"choices": choices})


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


# Each signup page: its form and template. Both continue at the same code page.
SIGNUP_PAGES = {
    "member": (signup.SignupForm, "accounts/signup.html"),
    "rabbi": (signup.SignupForm, "accounts/rabbi_signup.html"),
    "owner": (signup.SignupForm, "accounts/owner_signup.html"),
}

# Where each kind of applicant goes after the code, to fill in the application.
APPLICATION_PAGES = {
    "rabbi": "accounts:rabbi_application",
    "owner": "accounts:owner_application",
}


# An application's role, as approvals words it, to the role it grants.
APPLIED_ROLES = {"rabbi": RABBI, "charity owner": CHARITY_OWNER}
# The role each signup page signs up for, and the address of each application.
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


def _cannot_apply(request, role=None):
    """None if this user may apply; else where to send them (D-YOSEF-roles-separate).

    Any signed-in account may apply as a rabbi or charity owner, one application at
    a time: while one waits for an admin it is shown instead. A rejection is not a
    waiting application, so the account may ask again (D-099). A role already held,
    however it was given, can't be applied for (`role`; None means any role). An
    account with no role yet (a rabbi or owner who signed up but has not completed
    the application) may apply.
    """
    if not request.user.is_authenticated:
        return redirect("accounts:login")
    waiting = approvals.pending_application_roles(request.user)
    applicable = applicable_roles(request.user, pending_applications=waiting)
    if role is not None and role not in applicable:
        # Held already, or asked for and still waiting: both are answered by the page
        # that says where that stands.
        return redirect(dashboard_url(role) if role not in waiting else "accounts:pending")
    if not applicable:
        return redirect(dashboard_for(request.user))
    return None


def _next_application_url(request):
    """The application page this signup owes next, or the pending page when none is left.

    One signup may ask for several roles (D-100); they run in a fixed order, one page
    each, and the queue lives in the session so a closed tab resumes where it stopped.
    """
    role = signup.next_application(request)
    if role is None:
        return reverse("accounts:pending")
    return reverse(APPLICATION_URL_NAMES[role])


def _after_submit(request, outcome, role):
    """The application is in: step to the next one, or say where it stands."""
    if outcome is approvals.SubmitOutcome.ALREADY_GRANTED:
        return redirect(dashboard_url(role))
    signup.finish_application(request)
    return redirect(_next_application_url(request))


@login_required
@require_http_methods(["GET", "POST"])
def rabbi_application_view(request):
    """The rabbi's details for the admin. The user is the one logged in, never from the URL."""
    elsewhere = _cannot_apply(request, RABBI)
    if elsewhere:
        return elsewhere
    form = RabbiApplicationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        outcome = approvals.submit_rabbi_request(
            request.user,
            form.cleaned_data["display_name"],
            form.cleaned_data["title"],
            batch_id=signup.signup_batch(request),
        )
        return _after_submit(request, outcome, RABBI)
    return render(request, "accounts/rabbi_application.html", {"form": form})


def _add_charity_url():
    """Where "Add a charity" goes, with `owner=1` ticking "I run this charity"."""
    return reverse("charities:add") + "?owner=1"


CLAIM_ERRORS = {
    approvals.SubmitOutcome.NO_SUCH_CHARITY: "That charity isn't in MaaserMart. Search again.",
}


@login_required
@require_http_methods(["GET", "POST"])
def owner_application_view(request):
    """Find your charity and claim it (§6.2.2.1). The claimant is the one logged in.

    The search box asks this same view for results as the applicant types (htmx
    sends `HX-Request`, and only the results come back). Without JavaScript it
    submits as a normal form and the whole page shows them.
    """
    elsewhere = _cannot_apply(request, CHARITY_OWNER)
    if elsewhere:
        return elsewhere
    error = None
    status = 200
    if request.method == "POST":
        try:
            charity_id = int(request.POST.get("charity_id", ""))
        except ValueError:
            charity_id = None
        if charity_id is not None:
            outcome = approvals.submit_owner_claim(
                request.user, charity_id, batch_id=signup.signup_batch(request)
            )
            if outcome is not approvals.SubmitOutcome.NO_SUCH_CHARITY:
                return _after_submit(request, outcome, CHARITY_OWNER)
        error = CLAIM_ERRORS[approvals.SubmitOutcome.NO_SUCH_CHARITY]
        status = 400
    term = request.GET.get("q", "")
    results = charities.search_charities(term)
    context = {"results": results, "term": term}
    if request.headers.get("HX-Request"):
        return render(request, "accounts/_owner_charity_results.html", context)
    context.update(error=error, add_charity_url=_add_charity_url())
    return render(request, "accounts/owner_application.html", context, status=status)


@login_required
def apply_view(request):
    """Add a role: every one this account does not hold yet (D-098).

    Member is added at once from here; the other two are applications an admin
    decides. §6.2.2 and UC-02 make this the page a signed-in account uses to take
    a second role, so it must offer the member role as well (it did not).

    One application at a time (D-YOSEF-roles-separate) still holds: an account with
    one waiting for an admin is offered the member role only, which is not an
    application and is the one thing that makes the waiting account useful. A
    rejection frees the page for another try (D-099).
    """
    waiting = approvals.pending_application_roles(request.user)
    application = approvals.latest_application(request.user)
    applicable = applicable_roles(request.user, pending_applications=waiting)
    if not applicable:
        if waiting:
            return redirect("accounts:pending")
        return redirect(dashboard_for(request.user))
    context = {"applicable": applicable, "application": application}
    return render(request, "accounts/choose_application.html", context)


@login_required
def pending_view(request):
    """The nav's "My application": the state of this user's application."""
    application = approvals.latest_application(request.user)
    if application is None:
        return redirect("accounts:apply")
    role, status = application
    context = {"role": role, "status": status}
    # A signup that asked for several roles may still owe one application page; say so
    # here, so a closed tab resumes where it stopped (D-100).
    waiting = signup.next_application(request)
    if waiting is not None:
        context["next_application"] = {
            "role": waiting,
            "url": reverse(APPLICATION_URL_NAMES[waiting]),
        }
    if status == approvals.Status.REJECTED:
        context["message"] = approvals.rejected_message(role)
    elif status == approvals.Status.APPROVED:
        # A request of another kind (a new charity) grants no role, so none can be missing.
        if role not in APPLIED_ROLES or APPLIED_ROLES[role] in find_role(request.user):
            context["message"] = (
                f"Your {role} application was approved. "
                f"Your {role} dashboard is in the menu at the top."
            )
        else:
            context["message"] = (
                f"Your {role} application was approved, but your account no longer has "
                f"that role. If you think this is a mistake, please email {settings.SUPPORT_EMAIL}."
            )
    return render(request, "accounts/pending.html", context)
