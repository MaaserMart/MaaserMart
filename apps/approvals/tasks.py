"""Emails approvals sends itself, through Celery (§4.14)."""

from celery import shared_task
from django.core.mail import send_mail


@shared_task(autoretry_for=(OSError,), retry_backoff=True, max_retries=3)
def send_to_address(email, subject, message):
    """Email someone with no account, e.g. a visitor told the decision on their request."""
    send_mail(subject=subject, message=message, from_email=None, recipient_list=[email])
