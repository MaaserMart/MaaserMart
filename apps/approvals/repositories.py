"""Data access for APPROVAL_REQUEST and its child tables (§5.2.5-5.2.8).

`ApprovalRepository` is the interface approvals' services depend on.
`DjangoApprovalRepository` is the one implementation that talks to Postgres. The
services keep the rules: who may apply, what an approval grants, which email is
sent, and how a batch is shown. This module answers "what rows exist" and writes
them.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from .models import ApprovalRequest, EditRequest, NewCharityRequest, OwnerClaimRequest

Kind = ApprovalRequest.Kind
Status = ApprovalRequest.Status


@dataclass(frozen=True)
class EditRow:
    """A waiting edit, as the newest-wins replacement step needs it."""

    id: int
    sender_id: int | None
    field: str


@dataclass(frozen=True)
class RequestRow:
    """One APPROVAL_REQUEST with the child fields a decision or the queue needs.

    `charity_id` comes from whichever child row this kind has: the claimed
    charity, the charity being added, or the charity an edit is for. `field`,
    `old_value` and `new_value` are set for an edit only.
    """

    id: int
    kind: str
    status: str
    submitted_at: datetime
    batch_id: uuid.UUID
    submitted_by_id: int | None
    charity_id: int | None = None
    contact_email: str | None = None
    field: str | None = None
    old_value: str | None = None
    new_value: str | None = None
    target_type: str | None = None
    has_child: bool = True

    @property
    def decidable(self) -> bool:
        """Profile edits (a rabbi's title) have no screen yet, so the queue can't decide them."""
        if self.kind == Kind.EDIT:
            return self.has_child and self.target_type == EditRequest.TargetType.CHARITY
        return self.kind in {
            Kind.RABBI,
            Kind.OWNER_CLAIM,
            Kind.NEW_CHARITY,
            Kind.EDIT,
        }


def _row(request: ApprovalRequest) -> RequestRow:
    claim = getattr(request, "owner_claim", None)
    new_charity = getattr(request, "new_charity", None)
    edit = getattr(request, "edit", None)
    charity_id = None
    contact_email = None
    if claim is not None:
        charity_id = claim.charity_id
    elif new_charity is not None:
        charity_id = new_charity.charity_id
        contact_email = new_charity.contact_email
    elif edit is not None:
        charity_id = edit.charity_id
    return RequestRow(
        id=request.pk,
        kind=request.kind,
        status=request.status,
        submitted_at=request.submitted_at,
        batch_id=request.batch_id,
        submitted_by_id=request.submitted_by_id,
        charity_id=charity_id,
        contact_email=contact_email,
        field=edit.field if edit is not None else None,
        old_value=edit.old_value if edit is not None else None,
        new_value=edit.new_value if edit is not None else None,
        target_type=edit.target_type if edit is not None else None,
        has_child=any(child is not None for child in (claim, new_charity, edit))
        or request.kind == Kind.RABBI,
    )


class ApprovalRepository(Protocol):
    """Every read and write the approval services need."""

    def pending_application_kinds(self, user_id) -> tuple[str, ...]: ...

    def create_request(self, kind, submitted_by_id, batch_id) -> int: ...

    def create_owner_claim(self, request_id, charity_id) -> None: ...

    def create_new_charity(self, request_id, charity_id, contact_email) -> None: ...

    def create_edit(self, request_id, charity_id, field, old_value, new_value) -> None: ...

    def decide(self, request_id, status, admin_id, now) -> None: ...

    def latest_application(self, user_id) -> tuple[str, str] | None: ...

    def pending_count(self) -> int: ...

    def pending_edits(self, charity_id, fields) -> tuple[EditRow, ...]: ...

    def reject(self, request_ids, now) -> None: ...

    def queue_rows(self) -> tuple[RequestRow, ...]: ...

    def lock(self, request_id) -> RequestRow | None: ...

    def close_pending_claims(self, batch_id, charity_id, admin_id, now) -> int: ...


class DjangoApprovalRepository:
    """Approvals' four tables, read and written from the project database."""

    def pending_application_kinds(self, user_id) -> tuple[str, ...]:
        """Kinds of role application this account is waiting on, e.g. ("rabbi",).

        One at a time *per role*, not one per account: one signup may ask for two
        roles at once (D-100), and a rejected request frees its role again (D-099).
        """
        return tuple(
            ApprovalRequest.objects.filter(
                submitted_by_id=user_id,
                kind__in=(Kind.RABBI, Kind.OWNER_CLAIM),
                status=Status.PENDING,
            ).values_list("kind", flat=True)
        )

    def create_request(self, kind, submitted_by_id, batch_id) -> int:
        return ApprovalRequest.objects.create(
            kind=kind, submitted_by_id=submitted_by_id, batch_id=batch_id
        ).id

    def create_owner_claim(self, request_id, charity_id) -> None:
        OwnerClaimRequest.objects.create(approval_request_id=request_id, charity_id=charity_id)

    def create_new_charity(self, request_id, charity_id, contact_email) -> None:
        NewCharityRequest.objects.create(
            approval_request_id=request_id, charity_id=charity_id, contact_email=contact_email
        )

    def create_edit(self, request_id, charity_id, field, old_value, new_value) -> None:
        EditRequest.objects.create(
            approval_request_id=request_id,
            charity_id=charity_id,
            target_type=EditRequest.TargetType.CHARITY,
            field=field,
            old_value=old_value or None,
            new_value=new_value or "",
        )

    def decide(self, request_id, status, admin_id, now) -> None:
        ApprovalRequest.objects.filter(pk=request_id).update(
            status=status, decided_by_id=admin_id, decided_at=now
        )

    def latest_application(self, user_id) -> tuple[str, str] | None:
        row = (
            ApprovalRequest.objects.filter(
                submitted_by_id=user_id, kind__in=(Kind.RABBI, Kind.OWNER_CLAIM)
            )
            .order_by("-submitted_at", "-id")
            .values_list("kind", "status")
            .first()
        )
        return (row[0], row[1]) if row else None

    def pending_count(self) -> int:
        return ApprovalRequest.objects.filter(status=Status.PENDING).count()

    def pending_edits(self, charity_id, fields) -> tuple[EditRow, ...]:
        rows = (
            ApprovalRequest.objects.select_for_update(of=("self",))
            .filter(
                kind=Kind.EDIT,
                status=Status.PENDING,
                edit__target_type=EditRequest.TargetType.CHARITY,
                edit__charity_id=charity_id,
                edit__field__in=list(fields),
            )
            .order_by("pk")
            .values_list("pk", "submitted_by_id", "edit__field")
        )
        return tuple(EditRow(id=pk, sender_id=sender, field=field) for pk, sender, field in rows)

    def reject(self, request_ids, now) -> None:
        # decided_by stays empty: nobody rejected it, a newer edit replaced it.
        ApprovalRequest.objects.filter(pk__in=request_ids).update(
            status=Status.REJECTED, decided_at=now
        )

    def queue_rows(self) -> tuple[RequestRow, ...]:
        requests = (
            ApprovalRequest.objects.filter(status=Status.PENDING)
            .select_related("owner_claim", "new_charity", "edit")
            .order_by("submitted_at", "id")
        )
        return tuple(_row(request) for request in requests)

    def lock(self, request_id) -> RequestRow | None:
        request = (
            # Only the request row is locked: the child rows are left joins, and
            # Postgres refuses FOR UPDATE on the nullable side of an outer join.
            ApprovalRequest.objects.select_for_update(of=("self",))
            .select_related("owner_claim", "new_charity", "edit")
            .filter(pk=request_id)
            .first()
        )
        return _row(request) if request else None

    def close_pending_claims(self, batch_id, charity_id, admin_id, now) -> int:
        return ApprovalRequest.objects.filter(
            kind=Kind.OWNER_CLAIM,
            status=Status.PENDING,
            batch_id=batch_id,
            owner_claim__charity_id=charity_id,
        ).update(status=Status.REJECTED, decided_by_id=admin_id, decided_at=now)
