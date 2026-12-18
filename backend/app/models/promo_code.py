from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, UniqueConstraint, true
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin
from app.models.enums import DiscountType, enum_column_type


class PromoCode(TimestampMixin, Base):
    """
    Event-scoped discount code with a usage limit.

    Usage accounting:
        reserved_uses - held by PENDING bookings (returned if they expire/cancel)
        redeemed_uses - consumed by paid bookings (NOT returned on refund)
    The limit is enforced on (reserved_uses + redeemed_uses) both by an atomic
    conditional UPDATE in the service and by the CHECK constraint below.
    """

    __tablename__ = "promo_codes"
    __table_args__ = (
        UniqueConstraint("event_id", "code", name="uq_promo_codes_event_id_code"),
        CheckConstraint("discount_value > 0", name="discount_positive"),
        CheckConstraint(
            "discount_type <> 'PERCENTAGE' OR discount_value <= 100",
            name="percentage_at_most_100",
        ),
        CheckConstraint("usage_limit > 0", name="usage_limit_positive"),
        CheckConstraint("reserved_uses >= 0 AND redeemed_uses >= 0", name="uses_not_negative"),
        CheckConstraint("reserved_uses + redeemed_uses <= usage_limit", name="within_usage_limit"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"), index=True)
    # Always stored upper-cased; lookups normalise the user's input the same way.
    code: Mapped[str] = mapped_column(String(30))
    discount_type: Mapped[DiscountType] = mapped_column(enum_column_type(DiscountType))
    discount_value: Mapped[int]
    usage_limit: Mapped[int]
    reserved_uses: Mapped[int] = mapped_column(default=0)
    redeemed_uses: Mapped[int] = mapped_column(default=0)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_active: Mapped[bool] = mapped_column(default=True, server_default=true())
