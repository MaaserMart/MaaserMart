"""Data access for USER, ROLE_ASSIGNMENT, RABBI_PROFILE and CHARITY_OWNER
(§5.2.1-5.2.4).

`AccountRepository` is the interface the accounts services depend on.
`DjangoAccountRepository` is the one implementation that talks to Postgres. The
services keep the rules: which role a signup grants, when a lockout applies, what
an applicant may do. The repository only answers "what rows exist" and writes
them.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from django.db import transaction
from django.db.models import Q, Value
from django.db.models.functions import Lower

from .models import CharityOwner, RabbiProfile, RoleAssignment, User


@dataclass(frozen=True)
class RabbiIdentity:
    """A rabbi's public identity, as §5.2.3 stores it.

    `user_id` is USER's id, not RABBI_PROFILE's: HASKAMA stores the user, and
    the listing's filter compares user ids (D-045, audit Q3).
    """

    user_id: int
    display_name: str
    title: str | None

    @property
    def label(self) -> str:
        """The name as it is shown: title and name when there is a title.

        A rabbi may type his title into the name too ("Rabbi Moshe Cohen" with the
        title "Rabbi"); the title is then not added a second time.
        """
        if not self.title or self.display_name.lower().startswith(self.title.lower() + " "):
            return self.display_name
        return f"{self.title} {self.display_name}"


class AccountRepository(Protocol):
    """Every read and write the accounts services need."""

    def normalize_email(self, email: str) -> str: ...

    def email_taken(self, email: str) -> bool: ...

    def find_by_email(self, email: str) -> User | None: ...

    def find_by_id(self, user_id) -> User | None: ...

    def email_for(self, user_id) -> str | None: ...

    def create_user(self, username, email, password_hash) -> User: ...

    def roles(self, user_id) -> set[str]: ...

    def has_role(self, user_id, role) -> bool: ...

    def add_role(self, user_id, role) -> None: ...

    def remove_role(self, user_id, role) -> None: ...

    def add_ownership(self, user_id, charity_id) -> None: ...

    def owns_something(self, user_id) -> bool: ...

    def owned_charity_ids(self, user_id) -> list[int]: ...

    def search_rabbis(self, term: str) -> tuple[RabbiIdentity, ...]: ...

    def rabbi_identities(self, user_ids) -> dict[int, RabbiIdentity]: ...

    def emails(self, user_ids) -> dict[int, str]: ...

    def usernames(self, user_ids) -> dict[int, str]: ...

    def save_rabbi_profile(self, user_id, display_name, title) -> None: ...

    def set_password(self, user, password: str) -> None: ...


class DjangoAccountRepository:
    """Accounts' four tables, read and written from the project database."""

    def normalize_email(self, email: str) -> str:
        return User.objects.normalize_email(email)

    def email_taken(self, email: str) -> bool:
        """Any capitals. Uses the user_email_ci_uniq index; iexact would scan (D-032)."""
        return (
            User.objects.alias(email_lower=Lower("email"))
            .filter(email_lower=Lower(Value(email)))
            .exists()
        )

    def find_by_email(self, email: str) -> User | None:
        """The account with this address, ignoring capitals (D-032's unique index)."""
        return (
            User.objects.alias(email_lower=Lower("email"))
            .filter(email_lower=Lower(Value(email)))
            .first()
        )

    def find_by_id(self, user_id) -> User | None:
        if user_id is None:
            return None
        return User.objects.filter(pk=user_id).first()

    def email_for(self, user_id) -> str | None:
        return User.objects.filter(pk=user_id).values_list("email", flat=True).first()

    def create_user(self, username, email, password_hash) -> User:
        """One USER row; a unique index conflict raises IntegrityError for the caller."""
        return User.objects.create(username=username, email=email, password=password_hash)

    def roles(self, user_id) -> set[str]:
        return set(RoleAssignment.objects.filter(user_id=user_id).values_list("role", flat=True))

    def has_role(self, user_id, role) -> bool:
        if user_id is None:
            return False
        return RoleAssignment.objects.filter(user_id=user_id, role=role).exists()

    def add_role(self, user_id, role) -> None:
        RoleAssignment.objects.get_or_create(user_id=user_id, role=role)

    def remove_role(self, user_id, role) -> None:
        RoleAssignment.objects.filter(user_id=user_id, role=role).delete()

    def add_ownership(self, user_id, charity_id) -> None:
        CharityOwner.objects.get_or_create(user_id=user_id, charity_id=charity_id)

    def owns_something(self, user_id) -> bool:
        return CharityOwner.objects.filter(user_id=user_id).exists()

    def owned_charity_ids(self, user_id) -> list[int]:
        return list(
            CharityOwner.objects.filter(user_id=user_id)
            .order_by("created", "id")
            .values_list("charity_id", flat=True)
        )

    def search_rabbis(self, term: str) -> tuple[RabbiIdentity, ...]:
        # Only approved rabbis: a pending or rejected applicant also has a profile
        # (§6.2.2.5 saves it with the request), but must not appear as a rabbi.
        profiles = (
            RabbiProfile.objects.filter(user__role_assignments__role=RoleAssignment.Role.RABBI)
            .select_related("user")
            .order_by("display_name", "user_id")
        )
        if term.strip():
            needle = term.strip()
            profiles = profiles.filter(
                Q(display_name__icontains=needle) | Q(user__username__icontains=needle)
            )
        return tuple(
            RabbiIdentity(
                user_id=profile.user_id, display_name=profile.display_name, title=profile.title
            )
            for profile in profiles
        )

    def rabbi_identities(self, user_ids) -> dict[int, RabbiIdentity]:
        ids = list(dict.fromkeys(user_ids))
        if not ids:
            return {}
        profiles = RabbiProfile.objects.filter(user_id__in=ids)
        return {
            profile.user_id: RabbiIdentity(
                user_id=profile.user_id, display_name=profile.display_name, title=profile.title
            )
            for profile in profiles
        }

    def emails(self, user_ids) -> dict[int, str]:
        ids = list(dict.fromkeys(user_ids))
        if not ids:
            return {}
        return dict(User.objects.filter(pk__in=ids).values_list("pk", "email"))

    def usernames(self, user_ids) -> dict[int, str]:
        ids = list(dict.fromkeys(user_ids))
        if not ids:
            return {}
        return dict(User.objects.filter(pk__in=ids).values_list("pk", "username"))

    def save_rabbi_profile(self, user_id, display_name, title) -> None:
        RabbiProfile.objects.update_or_create(
            user_id=user_id, defaults={"display_name": display_name, "title": title or None}
        )

    def set_password(self, user, password: str) -> None:
        with transaction.atomic():
            user.set_password(password)
            user.save(update_fields=["password"])
