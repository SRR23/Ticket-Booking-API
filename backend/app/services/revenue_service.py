"""
Organizer sales and revenue reporting.

Definitions (all amounts in minor units):
    gross_revenue      = sum of successful payments
    refunded_amount    = sum of refunds issued
    retained_revenue   = gross_revenue - refunded_amount
    platform_fee       = PLATFORM_FEE_PERCENT of retained_revenue (rounded half up)
    organizer_earnings = retained_revenue - platform_fee

The fee is charged on *retained* revenue, so when a ticket is refunded the
platform's fee on that money is reversed too: 1000 paid, 500 refunded ->
500 retained -> 50 fee -> 450 to the organizer.

Only paid tickets count as sold; PENDING reservations are reported separately.
"""

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models import Booking, BookingItem, Event, Payment, Refund, User
from app.models.enums import BookingStatus, PaymentStatus
from app.schemas.report import EventSalesReport, OrganizerDashboard, RevenueTotals, TicketTypeSales
from app.services.event_service import get_event_for_management, list_events_for_organizer


def calculate_platform_fee(retained_revenue: int, fee_percent: int | None = None) -> int:
    percent = settings.PLATFORM_FEE_PERCENT if fee_percent is None else fee_percent
    # Integer "round half up": (x * p + 50) // 100 avoids float rounding errors.
    return (retained_revenue * percent + 50) // 100


async def build_event_report(session: AsyncSession, event: Event) -> EventSalesReport:
    gross_revenue = await session.scalar(
        select(func.coalesce(func.sum(Payment.amount), 0))
        .join(Booking, Booking.id == Payment.booking_id)
        .where(Booking.event_id == event.id, Payment.status == PaymentStatus.SUCCEEDED)
    )
    refunded_amount = await session.scalar(
        select(func.coalesce(func.sum(Refund.amount), 0))
        .join(Booking, Booking.id == Refund.booking_id)
        .where(Booking.event_id == event.id)
    )
    tickets_refunded = await session.scalar(
        select(func.coalesce(func.sum(BookingItem.quantity), 0))
        .join(Booking, Booking.id == BookingItem.booking_id)
        .where(Booking.event_id == event.id, Booking.status == BookingStatus.REFUNDED)
    )
    pending_bookings = await session.scalar(
        select(func.count(Booking.id)).where(
            Booking.event_id == event.id, Booking.status == BookingStatus.PENDING
        )
    )

    # Primary-key lookup; the session's identity map makes repeats for the same organizer free.
    organizer = await session.get(User, event.organizer_id)

    retained_revenue = gross_revenue - refunded_amount
    platform_fee = calculate_platform_fee(retained_revenue)
    return EventSalesReport(
        event_id=event.id,
        title=event.title,
        organizer_id=event.organizer_id,
        organizer_name=organizer.full_name,
        starts_at=event.starts_at,
        status=event.status,
        tickets_sold=sum(ticket_type.sold_quantity for ticket_type in event.ticket_types),
        tickets_reserved=sum(ticket_type.reserved_quantity for ticket_type in event.ticket_types),
        tickets_refunded=tickets_refunded,
        pending_bookings=pending_bookings,
        ticket_types=[
            TicketTypeSales(
                ticket_type_id=ticket_type.id,
                name=ticket_type.name,
                price=ticket_type.price,
                total_quantity=ticket_type.total_quantity,
                sold_quantity=ticket_type.sold_quantity,
                reserved_quantity=ticket_type.reserved_quantity,
                available_quantity=ticket_type.available_quantity,
            )
            for ticket_type in event.ticket_types
        ],
        revenue=RevenueTotals(
            gross_revenue=gross_revenue,
            refunded_amount=refunded_amount,
            retained_revenue=retained_revenue,
            platform_fee_percent=settings.PLATFORM_FEE_PERCENT,
            platform_fee=platform_fee,
            organizer_earnings=retained_revenue - platform_fee,
        ),
    )


async def get_event_report(session: AsyncSession, user: User, event_id: int) -> EventSalesReport:
    event = await get_event_for_management(session, user, event_id)
    return await build_event_report(session, event)


async def get_dashboard(session: AsyncSession, user: User) -> OrganizerDashboard:
    """
    All of the organizer's events plus grand totals.
    (One report per event keeps the code simple; a GROUP BY query would scale better.)
    """
    events = await list_events_for_organizer(session, user)
    reports = [await build_event_report(session, event) for event in events]

    retained_revenue = sum(report.revenue.retained_revenue for report in reports)
    gross_revenue = sum(report.revenue.gross_revenue for report in reports)
    platform_fee = sum(report.revenue.platform_fee for report in reports)
    return OrganizerDashboard(
        total_events=len(reports),
        tickets_sold=sum(report.tickets_sold for report in reports),
        tickets_refunded=sum(report.tickets_refunded for report in reports),
        revenue=RevenueTotals(
            gross_revenue=gross_revenue,
            refunded_amount=gross_revenue - retained_revenue,
            retained_revenue=retained_revenue,
            platform_fee_percent=settings.PLATFORM_FEE_PERCENT,
            platform_fee=platform_fee,
            organizer_earnings=retained_revenue - platform_fee,
        ),
        events=reports,
    )
