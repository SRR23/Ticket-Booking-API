"""
Refund policy and processing.

POLICY (whole booking, based on time left until the event starts):
    48 hours or more  -> 100% refund
    24 to 48 hours    ->  50% refund
    under 24 hours    ->  not refundable
    event cancelled by organizer -> 100% refund, always

Other rules:
- Only CONFIRMED (paid) bookings can be refunded, and only once
  (enforced by the UNIQUE booking_id on refunds as well).
- The refund is a percentage of what the customer actually paid (after promo).
- Refunded seats go back on sale.
- The promo code use is NOT given back, so a code can't be recycled by
  repeatedly buying and refunding.
- Refunds are processed instantly (simulated gateway); the policy is
  deterministic, so no manual approval step is needed.
"""

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BusinessRuleError, ConflictError, PermissionDeniedError
from app.core.time import utc_now
from app.models import Booking, Event, Refund, User
from app.models.enums import BookingStatus, RefundReason
from app.schemas.booking import RefundQuoteResponse
from app.services import booking_service, inventory_service

FULL_REFUND_MIN_HOURS = 48
PARTIAL_REFUND_MIN_HOURS = 24
PARTIAL_REFUND_PERCENT = 50

POLICY_DESCRIPTION = (
    f"{FULL_REFUND_MIN_HOURS}h+ before the event: 100%. "
    f"{PARTIAL_REFUND_MIN_HOURS}-{FULL_REFUND_MIN_HOURS}h: {PARTIAL_REFUND_PERCENT}%. "
    f"Under {PARTIAL_REFUND_MIN_HOURS}h: no refund. Event cancelled: 100%."
)


def calculate_refund_percent(hours_until_event: float) -> int:
    if hours_until_event >= FULL_REFUND_MIN_HOURS:
        return 100
    if hours_until_event >= PARTIAL_REFUND_MIN_HOURS:
        return PARTIAL_REFUND_PERCENT
    return 0


def calculate_refund_amount(amount_paid: int, refund_percent: int) -> int:
    # Integer floor in minor units: never refund more than the exact percentage.
    return amount_paid * refund_percent // 100


def _hours_until(event: Event) -> float:
    return (event.starts_at - utc_now()).total_seconds() / 3600


async def issue_refund(
    session: AsyncSession, booking: Booking, refund_percent: int, reason: RefundReason
) -> Refund:
    """Refund a locked CONFIRMED booking and return its seats to sale. Caller commits."""
    payment = await booking_service.get_successful_payment(session, booking.id)
    if payment is None:
        raise ConflictError("No successful payment found for this booking")

    refund = Refund(
        booking_id=booking.id,
        payment_id=payment.id,
        amount=calculate_refund_amount(payment.amount, refund_percent),
        refund_percent=refund_percent,
        reason=reason,
    )
    session.add(refund)
    for item in booking.items:
        await inventory_service.return_sold_seats(session, item.ticket_type_id, item.quantity)
    booking.status = BookingStatus.REFUNDED
    return refund


async def get_refund_quote(session: AsyncSession, customer: User, booking_id: int) -> RefundQuoteResponse:
    """What the customer would get back if they refunded right now (no side effects)."""
    booking = await booking_service.get_booking_for_user(session, customer, booking_id)
    hours_until_event = _hours_until(booking.event)
    refund_percent = calculate_refund_percent(hours_until_event)
    is_refundable = booking.status == BookingStatus.CONFIRMED and refund_percent > 0
    return RefundQuoteResponse(
        booking_id=booking.id,
        is_refundable=is_refundable,
        refund_percent=refund_percent if is_refundable else 0,
        refund_amount=calculate_refund_amount(booking.total_amount, refund_percent) if is_refundable else 0,
        hours_until_event=round(hours_until_event, 2),
        policy=POLICY_DESCRIPTION,
    )


async def request_refund(session: AsyncSession, customer: User, booking_id: int) -> Booking:
    booking = await booking_service.lock_booking(session, booking_id)
    if booking.user_id != customer.id:
        raise PermissionDeniedError("This booking belongs to another user")
    if booking.status == BookingStatus.REFUNDED:
        raise ConflictError("This booking has already been refunded")
    if booking.status != BookingStatus.CONFIRMED:
        raise ConflictError(f"Only paid bookings can be refunded (status: {booking.status.value})")

    event = await session.get(Event, booking.event_id)
    refund_percent = calculate_refund_percent(_hours_until(event))
    if refund_percent == 0:
        raise BusinessRuleError(
            f"Refunds are not available within {PARTIAL_REFUND_MIN_HOURS} hours of the event"
        )

    await issue_refund(session, booking, refund_percent, RefundReason.CUSTOMER_REQUEST)
    await session.commit()
    return await booking_service.load_booking(session, booking_id)
