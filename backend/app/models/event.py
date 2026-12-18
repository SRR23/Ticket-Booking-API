from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.models.enums import EventStatus, enum_column_type

if TYPE_CHECKING:
    from app.models.ticket_type import TicketType


class Event(TimestampMixin, Base):
    __tablename__ = "events"

    id: Mapped[int] = mapped_column(primary_key=True)
    organizer_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    venue: Mapped[str] = mapped_column(String(200))
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    status: Mapped[EventStatus] = mapped_column(
        enum_column_type(EventStatus), default=EventStatus.DRAFT, index=True
    )

    # Ticket types are almost always needed together with the event, so they
    # are eagerly loaded ("selectin") to avoid lazy-loading in async code.
    ticket_types: Mapped[list["TicketType"]] = relationship(
        back_populates="event",
        lazy="selectin",
        order_by="TicketType.id",
        cascade="all, delete-orphan",
    )
