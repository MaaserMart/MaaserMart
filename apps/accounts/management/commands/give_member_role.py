"""Give the member role to every account that lacks it (D-YOSEF-stacked-roles).

Roles stack on member, and every signup is a member from now on. Accounts made
before that (approved rabbis and owners, pending applicants, admins made with
createsuperuser) lack it. Safe to run more than once: it only adds what is missing.
"""

from django.core.management.base import BaseCommand

from apps.accounts.models import RoleAssignment, User


class Command(BaseCommand):
    help = "Give the member role to every account that doesn't have it."

    def handle(self, *args, **options):
        missing = User.objects.exclude(role_assignments__role=RoleAssignment.Role.MEMBER)
        rows = [RoleAssignment(user=user, role=RoleAssignment.Role.MEMBER) for user in missing]
        RoleAssignment.objects.bulk_create(rows, ignore_conflicts=True)
        self.stdout.write(f"Gave the member role to {len(rows)} account(s).")
