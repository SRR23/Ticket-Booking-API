"""
Enqueue background jobs without importing the task modules.

Using task *names* (send_task) avoids a circular import between the services
(which schedule tasks) and the task modules (which call the services).
"""

import logging
from datetime import datetime, timedelta

from app.core.celery_app import celery_app

logger = logging.getLogger(__name__)

EXPIRE_BOOKING_TASK = "bookings.expire_booking"
EXPIRE_OVERDUE_BOOKINGS_TASK = "bookings.expire_overdue_bookings"

# Run slightly after the deadline so the "is it overdue?" check is clearly true.
EXPIRY_GRACE = timedelta(seconds=2)


def schedule_booking_expiry(booking_id: int, expires_at: datetime) -> None:
    """
    Best-effort: if Redis is down the booking is still valid, and the periodic
    sweep (Celery Beat) or the payment endpoint will expire it later.
    """
    try:
        celery_app.send_task(
            EXPIRE_BOOKING_TASK,
            args=[booking_id],
            eta=expires_at + EXPIRY_GRACE,
            retry=False,  # fail fast instead of blocking the request while Redis is down
        )
    except Exception:  # noqa: BLE001 - never fail a booking because the broker is unavailable
        logger.exception("Could not schedule expiry for booking %s; relying on periodic sweep", booking_id)
