"""Page logic for the charities app."""

from __future__ import annotations

import logging

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.db import DatabaseError
from django.http import Http404, HttpRequest, HttpResponse, HttpResponseRedirect
from django.shortcuts import redirect, render, resolve_url
from django.urls import reverse
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from apps.accounts import services as accounts
from apps.approvals import services as approvals
from apps.events import services as events

from .filters import keep_known_ids, requested_numbers, unknown_ids
from .forms import CharityEditForm, CharityRequestForm, ReviewForm
from .repositories import DjangoCharityRepository, DjangoFilterOptionsRepository
from .search import search_form
from .services import (
    EDIT_FIELDS,
    Page,
    can_edit,
    edit_values,
    filter_form,
    find_similar_charities,
    get_charity_page,
    get_haskama,
    get_link_url,
    get_user_review,
    list_charities,
    list_domains,
    list_locations,
    list_rabbis,
    save_review,
)
from .sorting import sort_form
from .state import PageState

logger = logging.getLogger(__name__)


def _canonical_page_address(request: HttpRequest, page: Page) -> str | None:
    """The address of the page actually served, when it differs from the one asked for.

    Only `page` is corrected here: a junk, zero, negative or past-the-end number is a
    request for a page that is not the page served, so the reader is redirected to the
    one that is. A listing that names no page, or names the right one, is served as it
    stands, which is why a plain `/charity/` does not redirect.
    """
    asked = request.GET.get("page")
    if asked is None or asked == str(page.number):
        return None
    return "?" + page.state.query_string(page=page.number, page_size=page.page_size)


@require_GET
def listing(request: HttpRequest) -> HttpResponse:
    """Render the paginated list of charities, searched, narrowed and ordered as chosen."""
    # The whole address as one value; every form below reads its slice of it (D-068).
    state = PageState.from_query(request.GET)
    options_repository = DjangoFilterOptionsRepository()
    # Keyed by the list each group draws from, not by URL parameter.
    options = {
        "domains": list_domains(options_repository),
        "locations": list_locations(options_repository),
        "rabbis": list_rabbis(options_repository),
    }
    # A ticked id that names no row is not a filter (D-045), so the lists are
    # read before the filters are settled rather than after the page is counted.
    # What was dropped is remembered, so the sidebar can say why the page is wider
    # than the boxes suggest (issue #64).
    dropped = unknown_ids(state.filters, options)
    state = state.replaced(filters=keep_known_ids(state.filters, options))
    page: Page = list_charities(
        # Only approved charities, now that the approval queue publishes them
        # (D-042's flip, D-YOSEF-published-only).
        DjangoCharityRepository(),
        state,
    )
    # A page asked for as "99", "0", "-5" or "abc" is served as a real one. The
    # address is then wrong, and "two addresses that describe the same listing are
    # identical text" (D-068) stops being true, so the reader is sent to the address
    # of what he is actually looking at (issue #96).
    canonical = _canonical_page_address(request, page)
    if canonical is not None:
        return HttpResponseRedirect(canonical)
    return render(
        request,
        "charities/listing.html",
        {
            "page": page,
            "form": filter_form(
                page.state.filters,
                options,
                # Passed so the sidebar can say when a value was clamped into range.
                requested=requested_numbers(request.GET),
                # And when a ticked value named no row and was ignored.
                dropped=dropped,
            ),
            "sort_form": sort_form(page.state.sort),
            "search_form": search_form(page.state.search),
        },
    )


def _actor_id(request: HttpRequest) -> int | None:
    """The signed-in user's id, or None for a visitor (§5.2.17 allows both)."""
    return request.user.id if request.user.is_authenticated else None


def _count_visit(charity_id: int, action: str, **context) -> None:
    """Write one visit/click EVENT, and never let that write fail the page.

    §6.2.7 asks for exactly this: `record_event` is bookkeeping, so "Failed writes
    do not fail the page". `record_event` raises a `ValueError` when a reference
    does not exist (audit B6), and a visitor whose account was deleted mid-session
    is enough to trigger that — the charity is still there to show, and losing the
    count is cheaper than a 500. Database write failures are likewise logged
    without preventing the page or redirect from being served.
    """
    try:
        events.record_event(charity_id, action, **context)
    except (ValueError, DatabaseError):
        logger.warning(
            "visit not counted: charity_id=%s action=%s context=%s",
            charity_id,
            action,
            context,
            exc_info=True,
        )


def _charity_page(charity_id: int):
    """Use the same publication policy for reading and submitting a review."""
    charity = get_charity_page(DjangoCharityRepository(), charity_id)
    if charity is None:
        raise Http404("No charity with that id")
    return charity


def _can_review(user) -> bool:
    """Only a member writes a review (§8.7, UC-05, D-YOSEF-roles-separate)."""
    return user.is_authenticated and accounts.is_member(user.id)


def _review_context(request: HttpRequest, charity, form=None):
    can_review = _can_review(request.user)
    review = get_user_review(request.user, charity.id) if can_review else None
    if form is None and can_review:
        form = ReviewForm(
            initial={"rating": review.rating, "body": review.body} if review else None
        )
    return {
        "charity": charity,
        "review_form": form,
        "own_review": review,
        "can_review": can_review,
        "login_url": resolve_url(settings.LOGIN_URL),
        # §6.2.9.1: the rabbi's "Add/Edit your haskama" button, or None for anyone else.
        "haskama_action": _haskama_action(request, charity.id),
        # §6.2.15.1: the Edit button, for an owner of this charity or an admin.
        "can_edit": can_edit(request.user, charity.id),
    }


def detail(request: HttpRequest, charity_id: int) -> HttpResponse:
    """§6.2.7's charity page: everything known about one charity.

    The visit is recorded as a `view` EVENT (§5.2.21's visit count, §6.2.7's
    "writes events"), which is what makes the listing's popular and trending
    orders read real traffic instead of only seeded rows (audit M4).
    """
    charity = _charity_page(charity_id)
    _count_visit(charity_id, "view", user_id=_actor_id(request))
    return render(request, "charities/detail.html", _review_context(request, charity))


@require_POST
def review(request: HttpRequest, charity_id: int) -> HttpResponse:
    """Save one review per member and charity; a subsequent submission edits it."""
    detail_url = reverse("charities:detail", args=[charity_id])
    if not request.user.is_authenticated:
        return redirect_to_login(detail_url)
    if not _can_review(request.user):
        # Signed in, but not a member: the form is never offered to them.
        raise PermissionDenied("Only members can write reviews.")
    charity = _charity_page(charity_id)
    form = ReviewForm(request.POST)
    if not form.is_valid():
        return render(
            request, "charities/detail.html", _review_context(request, charity, form), status=400
        )
    had_review = get_user_review(request.user, charity_id) is not None
    save_review(request.user, charity_id, **form.cleaned_data)
    messages.success(request, f"Your review was {'updated' if had_review else 'added'}.")
    return redirect(f"{detail_url}#reviews-heading")


def _haskama_action(request: HttpRequest, charity_id: int) -> str | None:
    """The rabbi's button label for this charity (§6.2.9.1), or None for anyone else.

    A visitor costs no query; a signed-in user one, and a rabbi one more.
    """
    if not accounts.is_rabbi(_actor_id(request)):
        return None
    return "Edit your haskama" if get_haskama(request.user.id, charity_id) else "Add a haskama"


@require_GET
def link_redirect(request: HttpRequest, charity_id: int, link_id: int) -> HttpResponse:
    """Count a click on a charity's outbound link, then send the visitor there.

    §5.2.21 derives "link clicks" from EVENT, and §6.2.7 says the charity page
    writes events; without this, a click on a donate link is invisible (audit M4).
    GET only: a click is a write (it records an EVENT) and a redirect is not a
    place a form or a preflight should land (C3, C6).
    """
    url = get_link_url(DjangoCharityRepository(), charity_id, link_id)
    if url is None:
        raise Http404("No such link")
    _count_visit(charity_id, "link_click", link_id=link_id, user_id=_actor_id(request))
    return HttpResponseRedirect(url)


CLAIM_REFUSED = {
    approvals.SubmitOutcome.ALREADY_GRANTED: "You are already a charity owner.",
    approvals.SubmitOutcome.ALREADY_APPLIED: (
        "You have already sent an application, so you can't ask to own this one too. "
        "Untick the box to send the request without it."
    ),
}


@require_http_methods(["GET", "POST"])
def add(request: HttpRequest) -> HttpResponse:
    """§6.2.14: anyone asks for a new charity; an admin approves it (D-YOSEF-charity-addition).

    A look-alike (same name or same website) is a warning, not a block: the page
    shows it and the person may click "Request it anyway". A logged-in user who may
    still apply can also ask to own the charity (the owner signup's "Request a
    charity" button ticks that box with `?owner=1`).
    """
    offer_claim = approvals.can_apply(request.user)
    initial = {"claim": offer_claim and request.GET.get("owner") == "1"}
    visitor = not request.user.is_authenticated
    form = CharityRequestForm(request.POST or None, initial=initial, visitor=visitor)
    context = {"form": form, "offer_claim": offer_claim}
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        claim = offer_claim and data["claim"]
        similar = find_similar_charities(data["name"], form.links().values())
        if similar and not request.POST.get("add_anyway"):
            return render(request, "charities/add.html", {**context, "similar": similar})
        result = approvals.submit_new_charity(
            request.user,
            data["name"],
            data["tagline"],
            data["description"],
            form.links(),
            claim=claim,
            contact_email=data.get("contact_email"),
        )
        if result.outcome is not approvals.SubmitOutcome.SUBMITTED:
            context["error"] = CLAIM_REFUSED[result.outcome]
            return render(request, "charities/add.html", context, status=400)
        if result.published:
            messages.success(request, f"{data['name']} was added.")
            return redirect("charities:detail", charity_id=result.charity_id)
        if claim:
            return redirect("accounts:pending")
        request.session["charity_requested"] = data["name"]
        return redirect("charities:add_sent")
    status = 400 if request.method == "POST" else 200
    return render(request, "charities/add.html", context, status=status)


@require_GET
def add_sent(request: HttpRequest) -> HttpResponse:
    """The thank-you page after a request. Only the session that sent one sees it."""
    name = request.session.pop("charity_requested", None)
    if name is None:
        return redirect("charities:add")
    context = {"name": name}
    return render(request, "charities/add_done.html", context)


@require_http_methods(["GET", "POST"])
def edit(request: HttpRequest, charity_id: int) -> HttpResponse:
    """§6.2.15: an owner of this charity, or an admin, asks for changes (D-YOSEF-charity-edit).

    Anyone else gets 404, whatever id they type. Each changed field becomes its
    own request in the admin queue, replacing any edit to that field still
    waiting (the newest wins).
    """
    edit_url = reverse("charities:edit", args=[charity_id])
    if not request.user.is_authenticated:
        return redirect_to_login(edit_url)
    current = edit_values(charity_id)
    if current is None or not can_edit(request.user, charity_id):
        raise Http404("No charity you can edit with that id")
    form = CharityEditForm(request.POST or None, initial=current)
    context = {"form": form, "charity_id": charity_id, "charity_name": current["name"]}
    if request.method == "POST" and form.is_valid():
        changes = {}
        for field in EDIT_FIELDS:
            new_value = (form.cleaned_data[field] or "").strip()
            if new_value != current[field].strip():
                changes[field] = (current[field], new_value)
        if not changes:
            context["error"] = "You didn't change anything."
            return render(request, "charities/edit.html", context, status=400)
        approvals.submit_edit(request.user, charity_id, changes)
        if request.user.is_admin:
            messages.success(request, "Your changes were saved.")
            return redirect("charities:detail", charity_id=charity_id)
        request.session["charity_edited"] = current["name"]
        return redirect("charities:edit_sent", charity_id=charity_id)
    status = 400 if request.method == "POST" else 200
    return render(request, "charities/edit.html", context, status=status)


@require_GET
def edit_sent(request: HttpRequest, charity_id: int) -> HttpResponse:
    """The page after sending an edit. Only the session that sent one sees it."""
    name = request.session.pop("charity_edited", None)
    if name is None:
        return redirect("charities:detail", charity_id=charity_id)
    return render(request, "charities/edit_sent.html", {"name": name, "charity_id": charity_id})
