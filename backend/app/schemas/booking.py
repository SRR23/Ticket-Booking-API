from datetime import datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from app.core.config import settings
from app.models.enums import BookingStatus, EventStatus, PaymentStatus, RefundReason


class BookingItemRequest(BaseModel):
    ticket_type_id: int = Field(gt=0)
    quantity: int = Field(gt=0, le=settings.MAX_TICKETS_PER_BOOKING)


def _validate_items(items: list[BookingItemRequest]) -> list[BookingItemRequest]:
    ticket_type_ids = [item.ticket_type_id for item in items]
    if len(ticket_type_ids) != len(set(ticket_type_ids)):
        raise ValueError("each ticket type may appear only once; combine the quantities")
    total_tickets = sum(item.quantity for item in items)
    if total_tickets > settings.MAX_TICKETS_PER_BOOKING:
        raise ValueError(f"at most {settings.MAX_TICKETS_PER_BOOKING} tickets per booking")
    return items


BookingItemList = Annotated[
    list[BookingItemRequest], Field(min_length=1, max_length=10), AfterValidator(_validate_items)
]


class BookingCreate(BaseModel):
    event_id: int = Field(gt=0)
    items: BookingItemList
    promo_code: str | None = Field(default=None, max_length=30)


class PromoPreviewRequest(BaseModel):
    event_id: int = Field(gt=0)
    code: str = Field(min_length=1, max_length=30)
    items: BookingItemList


class PaymentRequest(BaseModel):
    """Simulated payment. `simulate_success=false` lets you test the declined path."""

    payment_method: Literal["MOCK_CARD", "MOCK_MOBILE_BANKING"] = "MOCK_CARD"
    simulate_success: bool = True


class BookingItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    ticket_type_id: int
    ticket_type_name: str
    unit_price: int
    quantity: int
    line_total: int


class BookingEventSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    venue: str
    starts_at: datetime
    status: EventStatus


class RefundResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    booking_id: int
    amount: int
    refund_percent: int
    reason: RefundReason
    created_at: datetime


class BookingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    reference: str
    status: BookingStatus
    event: BookingEventSummary
    items: list[BookingItemResponse]
    applied_promo_code: str | None
    subtotal_amount: int
    discount_amount: int
    total_amount: int
    expires_at: datetime
    confirmed_at: datetime | None
    created_at: datetime
    refund: RefundResponse | None


class PaymentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    booking_id: int
    amount: int
    status: PaymentStatus
    method: str
    transaction_reference: str
    created_at: datetime


class RefundQuoteResponse(BaseModel):
    booking_id: int
    is_refundable: bool
    refund_percent: int
    refund_amount: int
    hours_until_event: float
    policy: str
