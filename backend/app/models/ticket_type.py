from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.event import Event


class TicketType(TimestampMixin, Base):
    """
    A sellable tier of an event (e.g. VIP, Regular) and its seat inventory.

    Every seat is in exactly one bucket at any time:
        available -> reserved (booking created, unpaid)
        reserved  -> sold     (payment succeeded)
        reserved  -> available (booking expired / cancelled)
        sold      -> available (booking refunded)

    The CHECK constraints below make PostgreSQL reject any write that breaks
    this invariant, so even a bug in application code cannot overbook.
    """

    __tablename__ = "ticket_types"
    __table_args__ = (
        UniqueConstraint("event_id", "name", name="uq_ticket_types_event_id_name"),
        CheckConstraint("price >= 0", name="price_not_negative"),
        CheckConstraint("total_quantity > 0", name="total_positive"),
        CheckConstraint("available_quantity >= 0", name="available_not_negative"),
        CheckConstraint("reserved_quantity >= 0", name="reserved_not_negative"),
        CheckConstraint("sold_quantity >= 0", name="sold_not_negative"),
        CheckConstraint(
            "available_quantity + reserved_quantity + sold_quantity = total_quantity",
            name="quantities_add_up",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(50))
    # Price per ticket in minor currency units (paisa), integers avoid float rounding errors.
    price: Mapped[int]
    total_quantity: Mapped[int]
    available_quantity: Mapped[int]
    reserved_quantity: Mapped[int] = mapped_column(default=0)
    sold_quantity: Mapped[int] = mapped_column(default=0)

    event: Mapped["Event"] = relationship(back_populates="ticket_types", lazy="raise")
