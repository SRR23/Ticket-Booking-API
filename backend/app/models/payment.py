from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.enums import PaymentStatus, enum_column_type


class Payment(Base):
    """
    A (simulated) payment attempt. Failed attempts are kept for auditing.

    The partial unique index guarantees at the database level that a booking
    can never have more than one successful payment, even if two payment
    requests race each other.
    """

    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint("amount >= 0", name="amount_not_negative"),
        Index(
            "uq_payments_one_success_per_booking",
            "booking_id",
            unique=True,
            postgresql_where=text("status = 'SUCCEEDED'"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    booking_id: Mapped[int] = mapped_column(ForeignKey("bookings.id", ondelete="RESTRICT"), index=True)
    amount: Mapped[int]
    status: Mapped[PaymentStatus] = mapped_column(enum_column_type(PaymentStatus))
    method: Mapped[str] = mapped_column(String(30))
    # Would be the gateway's transaction id with a real payment provider.
    transaction_reference: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
