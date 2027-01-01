"""Tables owned by support (design doc §5.2.19)."""

from django.conf import settings
from django.db import models


class Ticket(models.Model):
    """§5.2.19 TICKET: help requests and charity reports."""

    class Kind(models.TextChoices):
        HELP = "help", "Help"
        REPORT = "report", "Report"

    class Status(models.TextChoices):
        RESPONDED = "responded", "Responded"
        NOT_RESPONDED = "not_responded", "Not responded"
        CLOSED = "closed", "Closed"

    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    kind = models.CharField(max_length=16, choices=Kind.choices)
    charity = models.ForeignKey(
        "charities.Charity", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    # Where the reply goes (§6.3 Tickets): a guest's verified address, or a signed-in
    # user's account address as it was when they filed (D-072, D-073).
    email = models.EmailField(null=True, blank=True)
    body = models.TextField()
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.NOT_RESPONDED)
    responded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    # The admin's answer, as emailed to the submitter (§6.3 Tickets, D-072).
    response = models.TextField(null=True, blank=True)
    responded = models.DateTimeField(null=True, blank=True)
    created = models.DateTimeField(auto_now_add=True)
    closed = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["status", "created"], name="ticket_status_created")]


class LogConsent(models.Model):
    """A submitter's answer to "may a technical supporter read this ticket's logs?"

    SRS 2.4 lets a technical supporter read relevant logs "when approved by the
    user", and §5.2 has no row that holds that approval. This is it (D-090): one
    row per help ticket, written when the ticket is filed, so the answer is a
    record rather than a cache entry that could expire. A report has no row: it
    is about a charity and stays with the admins.
    """

    ticket = models.OneToOneField(Ticket, on_delete=models.CASCADE, related_name="log_consent")
    approved = models.BooleanField()
    decided = models.DateTimeField(auto_now_add=True)
