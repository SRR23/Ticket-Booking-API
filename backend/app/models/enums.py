"""
All status / type enums in one place.

Stored in PostgreSQL as VARCHAR (native_enum=False) so adding a new value
later is a plain code change instead of an ALTER TYPE migration.
"""

import enum

from sqlalchemy import Enum as SAEnum


class UserRole(str, enum.Enum):
    CUSTOMER = "CUSTOMER"
    ORGANIZER = "ORGANIZER"
    ADMIN = "ADMIN"


class EventStatus(str, enum.Enum):
    DRAFT = "DRAFT"  # visible only to its organizer, not bookable
    PUBLISHED = "PUBLISHED"  # visible to everyone, bookable
    CANCELLED = "CANCELLED"  # all bookings cancelled / fully refunded


class DiscountType(str, enum.Enum):
    PERCENTAGE = "PERCENTAGE"  # discount_value is a percent (1-100)
    FIXED = "FIXED"  # discount_value is an amount in minor units


class BookingStatus(str, enum.Enum):
    PENDING = "PENDING"  # seats reserved, waiting for payment
    CONFIRMED = "CONFIRMED"  # paid, seats sold
    CANCELLED = "CANCELLED"  # cancelled before payment, seats released
    EXPIRED = "EXPIRED"  # not paid in time, seats released
    REFUNDED = "REFUNDED"  # paid then refunded, seats returned to sale


class PaymentStatus(str, enum.Enum):
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"


class RefundReason(str, enum.Enum):
    CUSTOMER_REQUEST = "CUSTOMER_REQUEST"
    EVENT_CANCELLED = "EVENT_CANCELLED"


def enum_column_type(enum_class: type[enum.Enum]) -> SAEnum:
    """VARCHAR-backed enum column type (see module docstring)."""
    return SAEnum(enum_class, native_enum=False, length=20)
