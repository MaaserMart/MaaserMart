"""The accounts services — notify."""

from __future__ import annotations

import logging

from apps.accounts.tasks import send_notice

logger = logging.getLogger(__name__)

# One repository for the app, so a caller can swap it by passing another (the
# same seam the other apps use).


def notify_user(user_id, subject, message):
    """Queue an email to a user by id. The address is read when it is sent.

    Returns False if the queue can't take it (e.g. the broker is down), so the
    caller can say the email didn't go instead of failing what it already saved.
    """
    try:
        send_notice.delay(user_id, subject, message)
    except Exception:
        logger.exception("Could not queue an email to user %s", user_id)
        return False
    return True
