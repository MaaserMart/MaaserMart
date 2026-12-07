"""Public interface of the approvals app.

Other apps call only the functions defined here, never this app's models.
"""

import enum
import hashlib
import logging
import uuid
from dataclasses import dataclass
from datetime import datetime
from functools import partial

from django.conf import settings
from django.db import connection, transaction
from django.utils import timezone

from apps.accounts import services as accounts
from apps.charities import services as charities

from .models import ApprovalRequest, EditRequest, NewCharityRequest, OwnerClaimRequest
from .tasks import send_to_address

logger = logging.getLogger(__name__)

Kind = ApprovalRequest.Kind
Status = ApprovalRequest.Status

# The kinds an admin can approve or reject from the queue so far.
DECIDABLE_KINDS = {Kind.RABBI, Kind.OWNER_CLAIM, Kind.NEW_CHARITY, Kind.EDIT}

# Requests for a role. An account sends one of these at most; asking for a new
# charity is not one, so anyone may ask for many (D-YOSEF-charity-addition).
ROLE_KINDS = {Kind.RABBI, Kind.OWNER_CLAIM}

# The role each kind of application asks for, in the words the applicant sees.
ROLE_WORDS = {Kind.RABBI: "rabbi", Kind.OWNER_CLAIM: "charity owner"}


def role_words(kind):
    return ROLE_WORDS.get(kind) or Kind(kind).label.lower()


def decision_email(kind, approved, charity_name=None, field_label=None):
    """The subject and body of the email that tells the applicant the decision."""
    # A subject is one line; a name saved before names refused line breaks would
    # otherwise make the mail library drop the whole email.
    charity_name = " ".join((charity_name or "").split()) or charity_name
    if kind == Kind.EDIT:
        what = f"the {field_label.lower()} of {charity_name}"
        if approved:
            return (
                f"Your edit to {charity_name} is approved",
                f"Your change to {what} was approved and is now on MaaserMart.",
            )
        return (
            f"Your edit to {charity_name}",
            f"Your change to {what} wasn't approved. "
            f"If you think this is a mistake, please email {settings.SUPPORT_EMAIL}.",
        )
    if kind == Kind.NEW_CHARITY:
        if approved:
            return (
                f"{charity_name} is now on MaaserMart",
                f"Thank you. Your request to add {charity_name} was approved, "
                "and it is now in the charity listing.",
            )
        return (
            f"Your request to add {charity_name}",
            f"Your request to add {charity_name} to MaaserMart wasn't approved. "
            f"If you think this is a mistake, please email {settings.SUPPORT_EMAIL}.",
        )
    role = role_words(kind)
    if approved:
        return (
            f"Your MaaserMart {role} account is approved",
            f"Your {role} application was approved. You can now log in to MaaserMart.",
        )
    return f"Your MaaserMart {role} application", rejected_message(role)


def replaced_email(charity_name, field_label):
    """The subject and body of the email to someone whose waiting edit was replaced."""
    charity_name = " ".join((charity_name or "").split())
    return (
        f"Your edit to {charity_name} was replaced",
        f"Your change to the {field_label.lower()} of {charity_name} "
        "was replaced by a newer change.",
    )


def rejected_message(role):
    return (
        f"Your {role} application wasn't approved. If you think this is a mistake, "
        f"please email {settings.SUPPORT_EMAIL}."
    )


class SubmitOutcome(enum.Enum):
    SUBMITTED = "submitted"
    ALREADY_APPLIED = "already_applied"  # One application per account, whatever its outcome.
    ALREADY_GRANTED = "already_granted"
    NO_SUCH_CHARITY = "no_such_charity"


class DecideOutcome(enum.Enum):
    DONE = "done"
    DONE_EMAIL_FAILED = "done_email_failed"  # Decided and saved; the email didn't queue.
    DONE_CLAIM_CLOSED = "done_claim_closed"  # The ownership request sent with it closed too.
    NOT_FOUND = "not_found"
    ALREADY_DECIDED = "already_decided"  # Another admin got there first (§6.2.13.8).
    NOT_DECIDABLE = "not_decidable"  # A kind the queue can't decide yet.
    CHARITY_NOT_APPROVED = "charity_not_approved"  # A claim on a charity still hidden.


@dataclass(frozen=True)
class QueueItem:
    id: int
    kind: str
    kind_label: str
    submitted_at: datetime
    batch_id: uuid.UUID
    username: str | None  # None when the account was deleted.
    email: str | None
    detail: str
    decidable: bool


@dataclass(frozen=True)
class Batch:
    """The requests one submission created, shown together (§7.1.6).

    Requesting a new charity with a claim, or changing several fields of one
    charity, writes several APPROVAL_REQUEST rows in one transaction with the
    same `batch_id`. The queue groups them so an admin sees one submission, not
    its parts scattered among others.
    """

    id: uuid.UUID
    items: tuple[QueueItem, ...]

    @property
    def label(self) -> str:
        """A short, stable name for the group."""
        return str(self.id)[:8]

    @property
    def submitted_at(self) -> datetime:
        return min(item.submitted_at for item in self.items)


def _lock_requests_of(user_id):
    """Make one user's submissions take turns, so two clicks can't both pass the checks."""
    _take_turns(f"approvals:user:{user_id}")


def _lock_edits_of(charity_id):
    """Make edits to one charity take turns, so each sees the one it replaces."""
    _take_turns(f"approvals:charity-edit:{charity_id}")


def _take_turns(key):
    """Hold a lock on this key until the transaction ends."""
    lock_id = int.from_bytes(hashlib.sha256(key.encode()).digest()[:8], "big", signed=True)
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s)", [lock_id])


def submit_rabbi_request(user, display_name, title):
    """Ask to become a rabbi (§6.2.2.5). Saves the name and title and a pending request."""
    with transaction.atomic():
        _lock_requests_of(user.pk)
        if accounts.RABBI in accounts.find_role(user):
            return SubmitOutcome.ALREADY_GRANTED
        if _has_applied(user):
            return SubmitOutcome.ALREADY_APPLIED
        accounts.save_rabbi_profile(user.pk, display_name, title)
        ApprovalRequest.objects.create(submitted_by=user, kind=Kind.RABBI, batch_id=uuid.uuid4())
    return SubmitOutcome.SUBMITTED


def submit_owner_claim(user, charity_id):
    """Ask to own a charity already in the database (§6.2.2.5).

    Saves a pending request and which charity it is for. The user owns nothing
    until an admin approves (D-YOSEF-owner-signup).
    """
    with transaction.atomic():
        _lock_requests_of(user.pk)
        if accounts.CHARITY_OWNER in accounts.find_role(user):
            return SubmitOutcome.ALREADY_GRANTED
        if _has_applied(user):
            return SubmitOutcome.ALREADY_APPLIED
        # Only a published charity: a pending one belongs to whoever asked for it.
        if charities.get_published_charity_name(charity_id) is None:
            return SubmitOutcome.NO_SUCH_CHARITY
        request = ApprovalRequest.objects.create(
            submitted_by=user, kind=Kind.OWNER_CLAIM, batch_id=uuid.uuid4()
        )
        OwnerClaimRequest.objects.create(approval_request=request, charity_id=charity_id)
    return SubmitOutcome.SUBMITTED


def _has_applied(user):
    """One role application per account, of either kind and whatever its outcome."""
    return ApprovalRequest.objects.filter(submitted_by=user, kind__in=ROLE_KINDS).exists()


def can_apply(user):
    """Whether this account may still ask for the charity owner role."""
    if not user.is_authenticated:
        return False
    return accounts.CHARITY_OWNER not in accounts.find_role(user) and not _has_applied(user)


@dataclass(frozen=True)
class NewCharityOutcome:
    outcome: SubmitOutcome
    charity_id: int | None = None
    published: bool = False  # An admin's own request is approved at once (§6.2.14.1).


def submit_new_charity(
    user, name, tagline=None, description=None, links=None, claim=False, contact_email=None
):
    """Ask for a new charity to be added (§6.2.14). Anyone may ask, logged in or not.

    The charity is saved hidden with a pending NEW_CHARITY request. An admin's
    request is approved and published at once. With `claim`, the logged-in user
    also asks to own it: an OWNER_CLAIM request in the same batch, so the admin
    sees the two together (D-YOSEF-charity-addition).

    A visitor must give `contact_email` for the decision; a logged-in user's is
    ignored, because their account's address is used (D-YOSEF-new-charity-email).
    """
    submitted_by = user if user.is_authenticated else None
    contact_email = (contact_email or "").strip() or None
    if submitted_by is None and contact_email is None:
        raise ValueError("A visitor must give an email address")
    if submitted_by is not None:
        contact_email = None
    is_admin = submitted_by is not None and submitted_by.is_admin
    with transaction.atomic():
        if claim:
            if submitted_by is None:
                raise ValueError("Only a logged-in user can ask to own a charity")
            _lock_requests_of(user.pk)
            if accounts.CHARITY_OWNER in accounts.find_role(user):
                return NewCharityOutcome(SubmitOutcome.ALREADY_GRANTED)
            if _has_applied(user):
                return NewCharityOutcome(SubmitOutcome.ALREADY_APPLIED)
        charity_id = charities.create_charity(name, tagline, description, links)
        batch_id = uuid.uuid4()
        request = ApprovalRequest.objects.create(
            submitted_by=submitted_by, kind=Kind.NEW_CHARITY, batch_id=batch_id
        )
        if is_admin:
            request.status = Status.APPROVED
            request.decided_by = user
            request.decided_at = timezone.now()
            request.save(update_fields=["status", "decided_by", "decided_at"])
            charities.publish_charity(charity_id, by_user_id=user.pk)
        NewCharityRequest.objects.create(
            approval_request=request, charity_id=charity_id, contact_email=contact_email
        )
        if claim:
            claim_request = ApprovalRequest.objects.create(
                submitted_by=user, kind=Kind.OWNER_CLAIM, batch_id=batch_id
            )
            OwnerClaimRequest.objects.create(approval_request=claim_request, charity_id=charity_id)
    return NewCharityOutcome(SubmitOutcome.SUBMITTED, charity_id, published=is_admin)


# --- Charity edits (§6.2.15, D-YOSEF-charity-edit) ------------------------------

EditField = EditRequest.Field


def submit_edit(user, charity_id, changes):
    """Ask for changes to a charity (§6.2.15.5). `changes` is {field: (old, new)}.

    One EDIT request per field, all in one batch. The caller has checked
    `charities.can_edit`; this checks it again so no other caller can skip it.
    The newest edit to a field wins: one still waiting for the same field is
    closed as rejected, and whoever sent it is emailed unless they replaced it
    themselves (D-YOSEF-charity-edit). An admin's edits are approved and
    applied at once. Returns how many were filed.
    """
    if not charities.can_edit(user, charity_id):
        raise PermissionError("This user can't edit this charity")
    unknown = set(changes) - set(charities.EDIT_FIELDS)
    if unknown:
        raise ValueError(f"Not an editable charity field: {', '.join(sorted(unknown))}")
    batch_id = uuid.uuid4()
    now = timezone.now()
    with transaction.atomic():
        _lock_edits_of(charity_id)
        # Locked, so an admin can't decide a row between reading and closing it.
        replaced = list(
            ApprovalRequest.objects.select_for_update(of=("self",))
            .filter(
                kind=Kind.EDIT,
                status=Status.PENDING,
                edit__target_type=EditRequest.TargetType.CHARITY,
                edit__charity_id=charity_id,
                edit__field__in=list(changes),
            )
            .order_by("pk")
            .values_list("pk", "submitted_by_id", "edit__field")
        )
        # decided_by stays empty: nobody rejected it, a newer edit replaced it.
        ApprovalRequest.objects.filter(pk__in=[pk for pk, _, _ in replaced]).update(
            status=Status.REJECTED, decided_at=now
        )
        # Named before an admin's edit applies, so a rename doesn't change it.
        charity_name = charities.get_charity_name(charity_id)
        for _, sender_id, field in replaced:
            if sender_id is not None and sender_id != user.pk:
                subject, message = replaced_email(charity_name, EditField(field).label)
                transaction.on_commit(partial(accounts.notify_user, sender_id, subject, message))
        for field, (old_value, new_value) in changes.items():
            request = ApprovalRequest.objects.create(
                submitted_by=user, kind=Kind.EDIT, batch_id=batch_id
            )
            EditRequest.objects.create(
                approval_request=request,
                charity_id=charity_id,
                target_type=EditRequest.TargetType.CHARITY,
                field=field,
                old_value=old_value or None,
                new_value=new_value or "",
            )
            if user.is_admin:
                request.status = Status.APPROVED
                request.decided_by = user
                request.decided_at = timezone.now()
                request.save(update_fields=["status", "decided_by", "decided_at"])
                charities.apply_charity_edit(charity_id, field, new_value, by_user_id=user.pk)
    return len(changes)


def _short(value, limit=60):
    if not value:
        return "(empty)"
    return f"“{value}”" if len(value) <= limit else f"“{value[:limit]}…”"


def latest_application(user):
    """The user's latest request as (role in words, status), e.g. ("rabbi", "pending").

    None if the user never applied.
    """
    row = (
        ApprovalRequest.objects.filter(submitted_by=user, kind__in=ROLE_KINDS)
        .order_by("-submitted_at", "-id")
        .values_list("kind", "status")
        .first()
    )
    if row is None:
        return None
    kind, status = row
    return role_words(kind), status


def pending_count():
    return ApprovalRequest.objects.filter(status=Status.PENDING).count()


def get_requests():
    """Every pending request for the admin queue, oldest first (§6.2.13.5)."""
    requests = list(
        ApprovalRequest.objects.filter(status=Status.PENDING)
        .select_related("owner_claim", "new_charity", "edit")
        .order_by("submitted_at", "id")
    )
    user_ids = [r.submitted_by_id for r in requests if r.submitted_by_id]
    names = accounts.usernames(user_ids)
    addresses = accounts.emails(user_ids)
    rabbis = accounts.rabbi_identities(
        r.submitted_by_id for r in requests if r.kind == Kind.RABBI and r.submitted_by_id
    )
    # Every charity named in the queue, read in one query: this used to be a name
    # lookup per row (P2).
    charity_ids = []
    for r in requests:
        if r.kind == Kind.OWNER_CLAIM and hasattr(r, "owner_claim"):
            charity_ids.append(r.owner_claim.charity_id)
        elif r.kind == Kind.NEW_CHARITY and hasattr(r, "new_charity"):
            charity_ids.append(r.new_charity.charity_id)
        elif r.kind == Kind.EDIT and hasattr(r, "edit") and r.edit.charity_id:
            charity_ids.append(r.edit.charity_id)
    charity_names = charities.charity_names(charity_ids)
    items = []
    for r in requests:
        detail = ""
        if r.kind == Kind.RABBI and r.submitted_by_id in rabbis:
            detail = rabbis[r.submitted_by_id].label
        elif r.kind == Kind.OWNER_CLAIM and hasattr(r, "owner_claim"):
            charity_id = r.owner_claim.charity_id
            detail = f"Claims {charity_names.get(charity_id, '')} (#{charity_id})"
        elif r.kind == Kind.NEW_CHARITY and hasattr(r, "new_charity"):
            charity_id = r.new_charity.charity_id
            detail = f"Add {charity_names.get(charity_id, '')} (#{charity_id})"
        elif r.kind == Kind.EDIT and hasattr(r, "edit") and r.edit.charity_id:
            edit = r.edit
            name = charity_names.get(edit.charity_id, "")
            detail = (
                f"{name} (#{edit.charity_id}): {EditField(edit.field).label.lower()} "
                f"{_short(edit.old_value)} → {_short(edit.new_value)}"
            )
        items.append(
            QueueItem(
                id=r.pk,
                kind=r.kind,
                kind_label=Kind(r.kind).label,
                submitted_at=r.submitted_at,
                batch_id=r.batch_id,
                username=names.get(r.submitted_by_id),
                email=addresses.get(r.submitted_by_id) or _visitor_email(r),
                detail=detail,
                decidable=_decidable(r),
            )
        )
    return items


def get_batches() -> tuple[Batch, ...]:
    """The pending queue grouped by submission, oldest batch first (§7.1.6).

    A batch is shown as a unit but still decided request by request: §7.1.6's
    "decide a whole batch at once" is not specified further, and a field edit
    can legitimately be half accepted, so the queue does not invent a bulk write.
    """
    grouped: dict[uuid.UUID, list[QueueItem]] = {}
    for item in get_requests():
        grouped.setdefault(item.batch_id, []).append(item)
    batches = [
        Batch(
            id=batch_id,
            items=tuple(sorted(items, key=lambda item: (item.submitted_at, item.id))),
        )
        for batch_id, items in grouped.items()
    ]
    return tuple(sorted(batches, key=lambda batch: (batch.submitted_at, batch.label)))


def _decidable(request):
    """Profile edits (a rabbi's title) have no screen yet, so the queue can't decide them."""
    if request.kind == Kind.EDIT:
        edit = getattr(request, "edit", None)
        return edit is not None and edit.target_type == EditRequest.TargetType.CHARITY
    return request.kind in DECIDABLE_KINDS


def _visitor_email(request):
    if request.kind == Kind.NEW_CHARITY and hasattr(request, "new_charity"):
        return request.new_charity.contact_email
    return None


def _email_address(email, subject, message):
    """Queue an email to an address. False if the queue can't take it."""
    try:
        send_to_address.delay(email, subject, message)
    except Exception:
        logger.exception("Could not queue an email to a visitor")
        return False
    return True


def decide_request(request_id, approve, admin_user):
    """Approve or reject one request, and email the person who sent it (§6.2.13.5)."""
    # Filled by the on_commit callback. It runs before we return only when this
    # atomic block is the outermost transaction (no ATOMIC_REQUESTS, no caller's
    # atomic); otherwise it runs later and a failed email still reports DONE.
    emailed = []
    with transaction.atomic():
        # The row lock makes a second admin wait, then see it is already decided.
        request = ApprovalRequest.objects.select_for_update().filter(pk=request_id).first()
        if request is None:
            return DecideOutcome.NOT_FOUND
        if request.status != Status.PENDING:
            return DecideOutcome.ALREADY_DECIDED
        if not _decidable(request):
            return DecideOutcome.NOT_DECIDABLE
        if approve and request.kind == Kind.OWNER_CLAIM:
            # Nobody owns a charity that isn't published: approve the charity first.
            claim = OwnerClaimRequest.objects.filter(approval_request=request).first()
            if claim is None:
                return DecideOutcome.NOT_DECIDABLE
            if charities.get_published_charity_name(claim.charity_id) is None:
                return DecideOutcome.CHARITY_NOT_APPROVED
        request.status = Status.APPROVED if approve else Status.REJECTED
        request.decided_by = admin_user
        request.decided_at = timezone.now()
        request.save(update_fields=["status", "decided_by", "decided_at"])
        charity_name = None
        field_label = None
        visitor_email = None
        claim_closed = 0
        if request.kind == Kind.EDIT:
            edit = request.edit
            charity_name = charities.get_charity_name(edit.charity_id)
            field_label = EditField(edit.field).label
            if approve:
                charities.apply_charity_edit(
                    edit.charity_id, edit.field, edit.new_value, by_user_id=admin_user.pk
                )
        if request.kind == Kind.NEW_CHARITY:
            new_charity = NewCharityRequest.objects.filter(approval_request=request).first()
            if new_charity is None:
                transaction.set_rollback(True)
                return DecideOutcome.NOT_DECIDABLE
            charity_id, visitor_email = new_charity.charity_id, new_charity.contact_email
            charity_name = charities.get_charity_name(charity_id)
            if approve:
                # In the same transaction as the approval, so an approved charity
                # is never left hidden (D-038).
                charities.publish_charity(charity_id, by_user_id=admin_user.pk)
            else:
                # A claim on a charity that was never added could never be approved.
                claim_closed = ApprovalRequest.objects.filter(
                    kind=Kind.OWNER_CLAIM,
                    status=Status.PENDING,
                    batch_id=request.batch_id,
                    owner_claim__charity_id=charity_id,
                ).update(
                    status=Status.REJECTED, decided_by=admin_user, decided_at=request.decided_at
                )
        user_id = request.submitted_by_id
        if user_id is None and visitor_email:
            subject, message = decision_email(request.kind, approve, charity_name, field_label)
            transaction.on_commit(
                lambda: emailed.append(_email_address(visitor_email, subject, message))
            )
        if user_id is not None:
            # Each application grants exactly its own role. No role adds another
            # (D-YOSEF-roles-separate); a user who wants both applies for both.
            if approve and request.kind == Kind.RABBI:
                accounts.grant_role(user_id, accounts.RABBI)
            if approve and request.kind == Kind.OWNER_CLAIM:
                accounts.add_charity_owner(user_id, claim.charity_id)
            subject, message = decision_email(request.kind, approve, charity_name, field_label)
            if claim_closed:
                message += " Your request to be its owner was closed with it."
            # Only once the decision is saved, so a rolled-back decision sends nothing.
            transaction.on_commit(
                lambda: emailed.append(accounts.notify_user(user_id, subject, message))
            )
    if emailed == [False]:
        return DecideOutcome.DONE_EMAIL_FAILED
    return DecideOutcome.DONE_CLAIM_CLOSED if claim_closed else DecideOutcome.DONE
