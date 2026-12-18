from datetime import datetime

from pydantic import BaseModel

from app.models.enums import EventStatus


class RevenueTotals(BaseModel):
    """All amounts in minor units (paisa)."""

    gross_revenue: int
    refunded_amount: int
    retained_revenue: int
    platform_fee_percent: int
    platform_fee: int
    organizer_earnings: int


class TicketTypeSales(BaseModel):
    ticket_type_id: int
    name: str
    price: int
    total_quantity: int
    sold_quantity: int
    reserved_quantity: int
    available_quantity: int


class EventSalesReport(BaseModel):
    event_id: int
    title: str
    # Who owns the event; useful for admins, whose dashboard spans every organizer.
    organizer_id: int
    organizer_name: str
    starts_at: datetime
    status: EventStatus
    tickets_sold: int
    tickets_reserved: int
    tickets_refunded: int
    pending_bookings: int
    revenue: RevenueTotals
    ticket_types: list[TicketTypeSales]


class OrganizerDashboard(BaseModel):
    total_events: int
    tickets_sold: int
    tickets_refunded: int
    revenue: RevenueTotals
    events: list[EventSalesReport]
