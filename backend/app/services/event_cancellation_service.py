"""
Organizer/admin cancels an event: every customer is made whole in one transaction.

    PENDING bookings   -> CANCELLED (seats and promo uses released)
    CONFIRMED bookings -> REFUNDED at 100% (reason EVENT_CANCELLED)

Lock order: event row (FOR UPDATE) first, then its bookings. New bookings take
a FOR SHARE lock on the event, so none can slip in while we cancel.
"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import BusinessRuleError
from app.models import Booking, Event, User
from app.models.enums import BookingStatus, EventStatus, RefundReason
from app.services import booking_service, refund_service
from app.services.event_service import get_event_for_management


async def cancel_event(session: AsyncSession, user: User, event_id: int) -> Event:
    event = await get_event_for_management(session, user, event_id, lock_for_update=True)
    if event.status == EventStatus.CANCELLED:
        return event  # idempotent
    if event.status == EventStatus.DRAFT:
        raise BusinessRuleError("Draft events have no bookings; delete the draft instead")

    open_bookings = list(
        await session.scalars(
            select(Booking)
            .where(
                Booking.event_id == event.id,
                Booking.status.in_([BookingStatus.PENDING, BookingStatus.CONFIRMED]),
            )
            .options(selectinload(Booking.items))
            .order_by(Booking.id)
            .with_for_update()
        )
    )
    for booking in open_bookings:
        if booking.status == BookingStatus.PENDING:
            await booking_service.release_pending_booking(session, booking, BookingStatus.CANCELLED)
        else:
            await refund_service.issue_refund(session, booking, 100, RefundReason.EVENT_CANCELLED)

    event.status = EventStatus.CANCELLED
    await session.commit()
    # Seat counters were changed by SQL UPDATEs; reload so the response shows real values.
    return await session.scalar(
        select(Event).where(Event.id == event.id).execution_options(populate_existing=True)
    )
