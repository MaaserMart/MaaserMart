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

from .models import ApprovalRequest, EditRequest
from .repositories import ApprovalRepository, DjangoApprovalRepository
from .tasks import send_to_address

logger = logging.getLogger(__name__)

_repo: ApprovalRepository = DjangoApprovalRepository()

Kind = ApprovalRequest.Kind
Status = ApprovalRequest.Status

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
    ALREADY_APPLIED = "already_applied"  # An application is already waiting for an admin.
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


def submit_rabbi_request(user, display_name, title, batch_id=None):
    """Ask to become a rabbi (§6.2.2.5). Saves the name and title and a pending request.

    `batch_id` groups the applications one signup made, so the admin queue shows them
    together (design §7.1.6, D-100). Without it the request is a batch of its own.
    """
    with transaction.atomic():
        _lock_requests_of(user.pk)
        if accounts.RABBI in accounts.find_role(user):
            return SubmitOutcome.ALREADY_GRANTED
        if _has_applied(user, Kind.RABBI):
            return SubmitOutcome.ALREADY_APPLIED
        accounts.save_rabbi_profile(user.pk, display_name, title)
        _repo.create_request(Kind.RABBI, user.pk, batch_id or uuid.uuid4())
    return SubmitOutcome.SUBMITTED


def submit_owner_claim(user, charity_id, batch_id=None):
    """Ask to own a charity already in the database (§6.2.2.5).

    Saves a pending request and which charity it is for. The user owns nothing
    until an admin approves (D-YOSEF-owner-signup). `batch_id` groups it with the
    other applications of the same signup (D-100).
    """
    with transaction.atomic():
        _lock_requests_of(user.pk)
        if accounts.CHARITY_OWNER in accounts.find_role(user):
            return SubmitOutcome.ALREADY_GRANTED
        if _has_applied(user, Kind.OWNER_CLAIM):
            return SubmitOutcome.ALREADY_APPLIED
        # Only a published charity: a pending one belongs to whoever asked for it.
        if charities.get_published_charity_name(charity_id) is None:
            return SubmitOutcome.NO_SUCH_CHARITY
        request_id = _repo.create_request(Kind.OWNER_CLAIM, user.pk, batch_id or uuid.uuid4())
        _repo.create_owner_claim(request_id, charity_id)
    return SubmitOutcome.SUBMITTED


# The role each kind of application asks for, so a caller that speaks roles (every
# page that offers one) does not have to know the kinds' names.
KIND_ROLES = {Kind.RABBI: "rabbi", Kind.OWNER_CLAIM: "charity_owner"}


def pending_application_roles(user):
    """The roles this account has applied for and is still waiting on, e.g. ["rabbi"].

    Roles, not kinds: `owner_claim` is the `charity_owner` role, and the pages that
    decide what to offer speak roles (D-100).
    """
    return [
        KIND_ROLES[kind] for kind in _repo.pending_application_kinds(user.pk) if kind in KIND_ROLES
    ]


def _has_applied(user, kind):
    """One application at a time *per role* (D-099, D-100).

    One signup may ask for two roles, and each application page runs once; a role
    whose application is still waiting cannot be asked for twice.
    """
    return kind in _repo.pending_application_kinds(user.pk)


def can_apply(user):
    """Whether this account may still ask for the charity owner role."""
    if not user.is_authenticated:
        return False
    return accounts.CHARITY_OWNER not in accounts.find_role(user) and not _has_applied(
        user, Kind.OWNER_CLAIM
    )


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
            if _has_applied(user, Kind.OWNER_CLAIM):
                return NewCharityOutcome(SubmitOutcome.ALREADY_APPLIED)
        charity_id = charities.create_charity(name, tagline, description, links)
        batch_id = uuid.uuid4()
        request_id = _repo.create_request(
            Kind.NEW_CHARITY, submitted_by.pk if submitted_by else None, batch_id
        )
        if is_admin:
            _repo.decide(request_id, Status.APPROVED, user.pk, timezone.now())
            charities.publish_charity(charity_id, by_user_id=user.pk)
        _repo.create_new_charity(request_id, charity_id, contact_email)
        if claim:
            claim_id = _repo.create_request(Kind.OWNER_CLAIM, user.pk, batch_id)
            _repo.create_owner_claim(claim_id, charity_id)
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
        replaced = _repo.pending_edits(charity_id, changes)
        _repo.reject([row.id for row in replaced], now)
        # Named before an admin's edit applies, so a rename doesn't change it.
        charity_name = charities.get_charity_name(charity_id)
        for row in replaced:
            if row.sender_id is not None and row.sender_id != user.pk:
                subject, message = replaced_email(charity_name, EditField(row.field).label)
                transaction.on_commit(
                    partial(accounts.notify_user, row.sender_id, subject, message)
                )
        for field, (old_value, new_value) in changes.items():
            request_id = _repo.create_request(Kind.EDIT, user.pk, batch_id)
            _repo.create_edit(request_id, charity_id, field, old_value, new_value)
            if user.is_admin:
                _repo.decide(request_id, Status.APPROVED, user.pk, timezone.now())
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
    row = _repo.latest_application(user.pk)
    if row is None:
        return None
    kind, status = row
    return role_words(kind), status


def pending_application(user):
    """The application still waiting for an admin, or None (D-099).

    A rejected one is not an application in this sense: the account may ask again,
    and a roleless one keeps the member role on offer while it waits.
    """
    application = latest_application(user)
    if application is not None and application[1] == Status.PENDING:
        return application
    return None


def pending_count():
    return _repo.pending_count()


def get_requests():
    """Every pending request for the admin queue, oldest first (§6.2.13.5)."""
    requests = _repo.queue_rows()
    user_ids = [r.submitted_by_id for r in requests if r.submitted_by_id]
    names = accounts.usernames(user_ids)
    addresses = accounts.emails(user_ids)
    rabbis = accounts.rabbi_identities(
        r.submitted_by_id for r in requests if r.kind == Kind.RABBI and r.submitted_by_id
    )
    # Every charity named in the queue, read in one query: this used to be a name
    # lookup per row (P2).
    charity_names = charities.charity_names([r.charity_id for r in requests if r.charity_id])
    items = []
    for r in requests:
        detail = ""
        if r.kind == Kind.RABBI and r.submitted_by_id in rabbis:
            detail = rabbis[r.submitted_by_id].label
        elif r.kind == Kind.OWNER_CLAIM and r.charity_id is not None:
            detail = f"Claims {charity_names.get(r.charity_id, '')} (#{r.charity_id})"
        elif r.kind == Kind.NEW_CHARITY and r.charity_id is not None:
            detail = f"Add {charity_names.get(r.charity_id, '')} (#{r.charity_id})"
        elif r.kind == Kind.EDIT and r.charity_id is not None:
            name = charity_names.get(r.charity_id, "")
            detail = (
                f"{name} (#{r.charity_id}): {EditField(r.field).label.lower()} "
                f"{_short(r.old_value)} → {_short(r.new_value)}"
            )
        items.append(
            QueueItem(
                id=r.id,
                kind=r.kind,
                kind_label=Kind(r.kind).label,
                submitted_at=r.submitted_at,
                batch_id=r.batch_id,
                username=names.get(r.submitted_by_id),
                email=addresses.get(r.submitted_by_id) or r.contact_email,
                detail=detail,
                decidable=r.decidable,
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
        request = _repo.lock(request_id)
        if request is None:
            return DecideOutcome.NOT_FOUND
        if request.status != Status.PENDING:
            return DecideOutcome.ALREADY_DECIDED
        if not request.decidable or not request.has_child:
            return DecideOutcome.NOT_DECIDABLE
        if approve and request.kind == Kind.OWNER_CLAIM:
            # Nobody owns a charity that isn't published: approve the charity first.
            if charities.get_published_charity_name(request.charity_id) is None:
                return DecideOutcome.CHARITY_NOT_APPROVED
        decided_at = timezone.now()
        _repo.decide(
            request.id,
            Status.APPROVED if approve else Status.REJECTED,
            admin_user.pk,
            decided_at,
        )
        charity_name = None
        field_label = None
        visitor_email = None
        claim_closed = 0
        if request.kind == Kind.EDIT:
            charity_name = charities.get_charity_name(request.charity_id)
            field_label = EditField(request.field).label
            if approve:
                charities.apply_charity_edit(
                    request.charity_id, request.field, request.new_value, by_user_id=admin_user.pk
                )
        if request.kind == Kind.NEW_CHARITY:
            charity_id = request.charity_id
            visitor_email = request.contact_email
            charity_name = charities.get_charity_name(charity_id)
            if approve:
                # In the same transaction as the approval, so an approved charity
                # is never left hidden (D-038).
                charities.publish_charity(charity_id, by_user_id=admin_user.pk)
            else:
                # A claim on a charity that was never added could never be approved.
                claim_closed = _repo.close_pending_claims(
                    request.batch_id, charity_id, admin_user.pk, decided_at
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
                accounts.add_charity_owner(user_id, request.charity_id)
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
