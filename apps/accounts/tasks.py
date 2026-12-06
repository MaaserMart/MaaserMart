"""Emails accounts sends, through Celery (§4.14)."""

from celery import shared_task
from django.core.mail import send_mail

from common.verification import send_verification_code

from .models import User


@shared_task
def send_signup_code(email, code):
    """The shared verification-code email, worded for signup (D-079)."""
    send_verification_code(email, code, "signup")


@shared_task
def send_password_reset(email, url):
    """The one-use link that lets an account choose a new password (SRS FR 14-16)."""
    send_mail(
        subject="Reset your MaaserMart password",
        message=(
            "Someone asked to reset the password for this MaaserMart account. "
            f"If it was you, open this link:\n\n{url}\n\n"
            "If it wasn't, you can ignore this email; your password has not changed."
        ),
        from_email=None,
        recipient_list=[email],
    )


@shared_task
def send_notice(user_id, subject, message):
    """Email one user, e.g. an admin's decision. Nothing is sent if the account is gone."""
    email = User.objects.filter(pk=user_id).values_list("email", flat=True).first()
    if email:
        send_mail(subject=subject, message=message, from_email=None, recipient_list=[email])
