from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.models.enums import BookingStatus, enum_column_type

if TYPE_CHECKING:
    from app.models.event import Event
    from app.models.promo_code import PromoCode
    from app.models.refund import Refund


class Booking(TimestampMixin, Base):
    """
    One checkout by one customer for one event (may contain several ticket types).

    Amounts are snapshots taken at booking time, so later price changes never
    alter what an existing booking costs. All amounts are in minor units.
    """

    __tablename__ = "bookings"
    __table_args__ = (
        CheckConstraint("subtotal_amount >= 0", name="subtotal_not_negative"),
        CheckConstraint(
            "discount_amount >= 0 AND discount_amount <= subtotal_amount",
            name="discount_within_subtotal",
        ),
        CheckConstraint(
            "total_amount = subtotal_amount - discount_amount", name="total_matches"
        ),
        # Lets the expiry sweep find overdue PENDING bookings without a full scan.
        Index("ix_bookings_status_expires_at", "status", "expires_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    # Human-friendly code shown to the customer (e.g. "BK-7F3K9Q2M").
    reference: Mapped[str] = mapped_column(String(20), unique=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id", ondelete="RESTRICT"), index=True)
    promo_code_id: Mapped[int | None] = mapped_column(
        ForeignKey("promo_codes.id", ondelete="RESTRICT")
    )
    status: Mapped[BookingStatus] = mapped_column(
        enum_column_type(BookingStatus), default=BookingStatus.PENDING
    )
    subtotal_amount: Mapped[int]
    discount_amount: Mapped[int] = mapped_column(default=0)
    total_amount: Mapped[int]
    # Deadline for payment; after this the booking is expired and seats released.
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Relationships default to lazy="raise": async code must load them
    # explicitly (see booking_service.load_booking), never by accident.
    items: Mapped[list["BookingItem"]] = relationship(
        back_populates="booking", lazy="raise", cascade="all, delete-orphan"
    )
    event: Mapped["Event"] = relationship(lazy="raise")
    promo_code: Mapped["PromoCode | None"] = relationship(lazy="raise")
    refund: Mapped["Refund | None"] = relationship(lazy="raise", uselist=False)

    @property
    def applied_promo_code(self) -> str | None:
        return self.promo_code.code if self.promo_code else None


class BookingItem(Base):
    __tablename__ = "booking_items"
    __table_args__ = (
        UniqueConstraint("booking_id", "ticket_type_id", name="uq_booking_items_booking_ticket_type"),
        CheckConstraint("quantity > 0", name="quantity_positive"),
        CheckConstraint("line_total = unit_price * quantity", name="line_total_matches"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    booking_id: Mapped[int] = mapped_column(ForeignKey("bookings.id", ondelete="CASCADE"), index=True)
    ticket_type_id: Mapped[int] = mapped_column(
        ForeignKey("ticket_types.id", ondelete="RESTRICT"), index=True
    )
    # Snapshots: what the customer saw and paid, independent of later edits.
    ticket_type_name: Mapped[str] = mapped_column(String(50))
    unit_price: Mapped[int]
    quantity: Mapped[int]
    line_total: Mapped[int]

    booking: Mapped["Booking"] = relationship(back_populates="items", lazy="raise")
