"""
Booking lifecycle: reserve -> pay | cancel | expire.

Concurrency rules followed by every state change:
1. Lock the booking row (SELECT ... FOR UPDATE) before reading its status.
   Payment, cancellation and the expiry worker therefore run one after
   another for the same booking, never interleaved.
2. Re-check the status after acquiring the lock. Whoever comes second sees
   the new status and does nothing, so seats/promo uses are never released
   twice and a booking is never both paid and expired (idempotency).
3. Inventory and promo counters change only via atomic conditional UPDATEs
   (inventory_service / promo_service) inside the same transaction.
"""

import secrets
import string
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.exceptions import (
    BusinessRuleError,
    ConflictError,
    NotFoundError,
    PaymentFailedError,
    PermissionDeniedError,
)
from app.core.time import utc_now
from app.models import Booking, BookingItem, Event, Payment, User
from app.models.enums import BookingStatus, EventStatus, PaymentStatus
from app.schemas.booking import BookingCreate, PaymentRequest
from app.services import inventory_service, promo_service
from app.tasks import scheduling

REFERENCE_ALPHABET = string.ascii_uppercase + string.digits


def _generate_reference() -> str:
    return "BK-" + "".join(secrets.choice(REFERENCE_ALPHABET) for _ in range(8))


def _booking_details_options() -> tuple:
    """Everything a BookingResponse needs, loaded up front (async can't lazy-load)."""
    return (
        selectinload(Booking.items),
        selectinload(Booking.event),
        selectinload(Booking.promo_code),
        selectinload(Booking.refund),
    )


async def load_booking(session: AsyncSession, booking_id: int) -> Booking:
    booking = await session.scalar(
        select(Booking)
        .where(Booking.id == booking_id)
        .options(*_booking_details_options())
        .execution_options(populate_existing=True)
    )
    if booking is None:
        raise NotFoundError("Booking not found")
    return booking


async def lock_booking(session: AsyncSession, booking_id: int) -> Booking:
    """
    Row-lock the booking for the rest of the transaction.

    populate_existing makes sure we read the values *after* the lock was
    granted, not a stale copy from the session's identity map.
    """
    booking = await session.scalar(
        select(Booking)
        .where(Booking.id == booking_id)
        .options(selectinload(Booking.items))
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if booking is None:
        raise NotFoundError("Booking not found")
    return booking


def _ensure_owner(booking: Booking, user: User) -> None:
    if booking.user_id != user.id:
        raise PermissionDeniedError("This booking belongs to another user")


async def release_pending_booking(
    session: AsyncSession, booking: Booking, new_status: BookingStatus
) -> None:
    """Return a locked PENDING booking's seats and promo use. Caller commits."""
    for item in booking.items:
        await inventory_service.release_reserved_seats(session, item.ticket_type_id, item.quantity)
    if booking.promo_code_id is not None:
        await promo_service.release_reserved_use(session, booking.promo_code_id)
    booking.status = new_status


# ------------------------------------------------------------------ create


async def create_booking(session: AsyncSession, customer: User, data: BookingCreate) -> Booking:
    """
    Reserve seats (and optionally a promo use) in ONE transaction.

    If any step fails (sold out, bad promo...) the whole transaction rolls
    back, so no seats or promo uses leak.
    """
    now = utc_now()
    try:
        # FOR SHARE: many bookings may proceed in parallel, but an organizer
        # cancelling the event (FOR UPDATE) waits for them, and vice versa.
        event = await session.scalar(
            select(Event).where(Event.id == data.event_id).with_for_update(read=True)
        )
        if event is None or event.status != EventStatus.PUBLISHED:
            raise NotFoundError("Event not found or not open for booking")
        if event.starts_at <= now:
            raise BusinessRuleError("Ticket sales have closed for this event")

        # Lock ticket types in a fixed order (by id) so two multi-item bookings
        # can't deadlock by locking the same rows in opposite order.
        reserved_seats = [
            await inventory_service.reserve_seats(session, item.ticket_type_id, event.id, item.quantity)
            for item in sorted(data.items, key=lambda item: item.ticket_type_id)
        ]
        subtotal = sum(seats.unit_price * seats.quantity for seats in reserved_seats)

        promo_code_id = None
        discount = 0
        if data.promo_code:
            promo = await promo_service.reserve_promo_use(session, event.id, data.promo_code, now)
            promo_code_id = promo.id
            discount = promo_service.calculate_discount(promo.discount_type, promo.discount_value, subtotal)

        booking = Booking(
            reference=_generate_reference(),
            user_id=customer.id,
            event_id=event.id,
            promo_code_id=promo_code_id,
            status=BookingStatus.PENDING,
            subtotal_amount=subtotal,
            discount_amount=discount,
            total_amount=subtotal - discount,
            expires_at=now + timedelta(minutes=settings.BOOKING_RESERVATION_MINUTES),
            items=[
                BookingItem(
                    ticket_type_id=seats.ticket_type_id,
                    ticket_type_name=seats.ticket_type_name,
                    unit_price=seats.unit_price,
                    quantity=seats.quantity,
                    line_total=seats.unit_price * seats.quantity,
                )
                for seats in reserved_seats
            ],
        )
        session.add(booking)
        await session.commit()
    except Exception:
        await session.rollback()
        raise

    # Only after commit: the worker must be able to see the booking row.
    scheduling.schedule_booking_expiry(booking.id, booking.expires_at)
    return await load_booking(session, booking.id)


# ------------------------------------------------------------------- reads


async def list_bookings_for_user(session: AsyncSession, user: User) -> list[Booking]:
    return list(
        await session.scalars(
            select(Booking)
            .where(Booking.user_id == user.id)
            .options(*_booking_details_options())
            .order_by(Booking.created_at.desc(), Booking.id.desc())
        )
    )


async def get_booking_for_user(session: AsyncSession, user: User, booking_id: int) -> Booking:
    booking = await load_booking(session, booking_id)
    _ensure_owner(booking, user)
    return booking


# ------------------------------------------------------------------ cancel


async def cancel_booking(session: AsyncSession, customer: User, booking_id: int) -> Booking:
    """Customer gives up an unpaid booking; seats are released immediately."""
    booking = await lock_booking(session, booking_id)
    _ensure_owner(booking, customer)
    if booking.status == BookingStatus.CANCELLED:
        await session.rollback()  # already cancelled: idempotent no-op
        return await load_booking(session, booking_id)
    if booking.status != BookingStatus.PENDING:
        # Read the status before rollback: rollback expires loaded objects.
        current_status = booking.status.value
        await session.rollback()
        raise ConflictError(
            f"Only pending bookings can be cancelled (status: {current_status}). "
            "Paid bookings can be refunded instead."
        )
    await release_pending_booking(session, booking, BookingStatus.CANCELLED)
    await session.commit()
    return await load_booking(session, booking_id)


# ----------------------------------------------------------------- payment


async def pay_for_booking(
    session: AsyncSession, customer: User, booking_id: int, payment: PaymentRequest
) -> Booking:
    """
    Simulated payment. Idempotent: paying an already-confirmed booking returns
    it unchanged instead of charging twice. A real gateway's webhook would
    call this same confirmation logic.
    """
    now = utc_now()
    booking = await lock_booking(session, booking_id)
    _ensure_owner(booking, customer)

    if booking.status == BookingStatus.CONFIRMED:
        await session.rollback()
        return await load_booking(session, booking_id)
    if booking.status != BookingStatus.PENDING:
        current_status = booking.status.value
        await session.rollback()
        raise ConflictError(f"Booking cannot be paid (status: {current_status})")

    if booking.expires_at <= now:
        # The worker hasn't run yet, but the deadline has passed: expire it now.
        await release_pending_booking(session, booking, BookingStatus.EXPIRED)
        await session.commit()
        raise ConflictError("Reservation has expired and the seats were released. Please book again.")

    transaction_reference = "MOCK-" + secrets.token_hex(8).upper()
    if not payment.simulate_success:
        session.add(
            Payment(
                booking_id=booking.id,
                amount=booking.total_amount,
                status=PaymentStatus.FAILED,
                method=payment.payment_method,
                transaction_reference=transaction_reference,
            )
        )
        await session.commit()
        raise PaymentFailedError("Payment was declined. The reservation is kept until it expires.")

    session.add(
        Payment(
            booking_id=booking.id,
            amount=booking.total_amount,
            status=PaymentStatus.SUCCEEDED,
            method=payment.payment_method,
            transaction_reference=transaction_reference,
        )
    )
    for item in booking.items:
        await inventory_service.mark_reserved_as_sold(session, item.ticket_type_id, item.quantity)
    if booking.promo_code_id is not None:
        await promo_service.redeem_reserved_use(session, booking.promo_code_id)
    booking.status = BookingStatus.CONFIRMED
    booking.confirmed_at = now
    await session.commit()
    return await load_booking(session, booking_id)


async def get_successful_payment(session: AsyncSession, booking_id: int) -> Payment | None:
    return await session.scalar(
        select(Payment).where(Payment.booking_id == booking_id, Payment.status == PaymentStatus.SUCCEEDED)
    )


# ------------------------------------------------------------------ expiry


async def expire_booking_if_overdue(session: AsyncSession, booking_id: int) -> bool:
    """
    Called by the per-booking Celery task. Safe to run any number of times:
    returns True only for the run that actually expired the booking.
    """
    booking = await session.scalar(
        select(Booking)
        .where(Booking.id == booking_id)
        .options(selectinload(Booking.items))
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if booking is None or booking.status != BookingStatus.PENDING or booking.expires_at > utc_now():
        await session.rollback()
        return False
    await release_pending_booking(session, booking, BookingStatus.EXPIRED)
    await session.commit()
    return True


async def expire_overdue_bookings(session: AsyncSession, batch_size: int = 500) -> int:
    """
    Periodic safety-net sweep (Celery Beat): expires every overdue PENDING
    booking, e.g. if a worker restarted and lost its scheduled tasks.

    SKIP LOCKED: bookings currently being paid/cancelled are skipped instead of
    waited on; if they are still pending and overdue, the next sweep gets them.
    """
    overdue_bookings = list(
        await session.scalars(
            select(Booking)
            .where(Booking.status == BookingStatus.PENDING, Booking.expires_at <= utc_now())
            .options(selectinload(Booking.items))
            .order_by(Booking.expires_at)
            .limit(batch_size)
            .with_for_update(skip_locked=True)
            .execution_options(populate_existing=True)
        )
    )
    for booking in overdue_bookings:
        await release_pending_booking(session, booking, BookingStatus.EXPIRED)
    await session.commit()
    return len(overdue_bookings)
