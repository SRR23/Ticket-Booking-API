"""
Promo codes: management, validation and race-free usage accounting.

Lifecycle of one promo use (all counter changes are atomic SQL UPDATEs):
    booking created   -> reserved_uses + 1
    booking paid      -> reserved_uses - 1, redeemed_uses + 1
    booking expired / cancelled -> reserved_uses - 1   (use is given back)
    booking refunded  -> nothing                        (use is NOT given back)
"""

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BusinessRuleError, ConflictError, NotFoundError
from app.core.time import utc_now
from app.models import PromoCode, TicketType, User
from app.models.enums import DiscountType
from app.schemas.booking import PromoPreviewRequest
from app.schemas.promo import PromoCodeCreate, PromoCodeUpdate, PromoPreviewResponse
from app.services.event_service import get_event_for_management


@dataclass(frozen=True)
class ReservedPromo:
    """The promo fields needed to price a booking, captured at reservation time."""

    id: int
    code: str
    discount_type: DiscountType
    discount_value: int


def normalize_code(raw_code: str) -> str:
    return raw_code.strip().upper()


def calculate_discount(discount_type: DiscountType, discount_value: int, subtotal: int) -> int:
    """Discount in minor units, never more than the subtotal (total can't go negative)."""
    if discount_type == DiscountType.PERCENTAGE:
        discount = subtotal * discount_value // 100
    else:
        discount = discount_value
    return min(discount, subtotal)


def _ensure_promo_usable(promo: PromoCode | None, now: datetime) -> PromoCode:
    """Raise a specific, user-friendly error explaining why a promo can't be used."""
    if promo is None:
        raise NotFoundError("Promo code not found for this event")
    if not promo.is_active:
        raise BusinessRuleError("Promo code is not active")
    if promo.expires_at is not None and promo.expires_at <= now:
        raise BusinessRuleError("Promo code has expired")
    if promo.reserved_uses + promo.redeemed_uses >= promo.usage_limit:
        raise ConflictError("Promo code usage limit has been reached")
    return promo


async def _find_promo(session: AsyncSession, event_id: int, code: str) -> PromoCode | None:
    return await session.scalar(
        select(PromoCode).where(PromoCode.event_id == event_id, PromoCode.code == normalize_code(code))
    )


# ------------------------------------------------------- usage accounting


async def reserve_promo_use(
    session: AsyncSession, event_id: int, code: str, now: datetime
) -> ReservedPromo:
    """
    Atomically claim one use of the promo code.

    The usage-limit check and the increment happen in a single UPDATE, so
    concurrent bookings can never push usage over the limit.
    """
    result = await session.execute(
        update(PromoCode)
        .where(
            PromoCode.event_id == event_id,
            PromoCode.code == normalize_code(code),
            PromoCode.is_active.is_(True),
            or_(PromoCode.expires_at.is_(None), PromoCode.expires_at > now),
            PromoCode.reserved_uses + PromoCode.redeemed_uses < PromoCode.usage_limit,
        )
        .values(reserved_uses=PromoCode.reserved_uses + 1)
        .returning(PromoCode.id, PromoCode.code, PromoCode.discount_type, PromoCode.discount_value)
        .execution_options(synchronize_session=False)
    )
    claimed_row = result.one_or_none()
    if claimed_row is None:
        # Nothing was updated: find out why so the customer gets a clear message.
        _ensure_promo_usable(await _find_promo(session, event_id, code), now)
        raise ConflictError("Promo code usage limit has been reached")
    return ReservedPromo(*claimed_row)


async def release_reserved_use(session: AsyncSession, promo_code_id: int) -> None:
    """Booking expired or was cancelled: give the held use back."""
    await session.execute(
        update(PromoCode)
        .where(PromoCode.id == promo_code_id, PromoCode.reserved_uses > 0)
        .values(reserved_uses=PromoCode.reserved_uses - 1)
        .execution_options(synchronize_session=False)
    )


async def redeem_reserved_use(session: AsyncSession, promo_code_id: int) -> None:
    """Booking paid: the held use becomes a permanent redemption."""
    await session.execute(
        update(PromoCode)
        .where(PromoCode.id == promo_code_id, PromoCode.reserved_uses > 0)
        .values(
            reserved_uses=PromoCode.reserved_uses - 1,
            redeemed_uses=PromoCode.redeemed_uses + 1,
        )
        .execution_options(synchronize_session=False)
    )


# ------------------------------------------------------------- management


async def create_promo_code(
    session: AsyncSession, user: User, event_id: int, data: PromoCodeCreate
) -> PromoCode:
    event = await get_event_for_management(session, user, event_id)
    promo = PromoCode(
        event_id=event.id,
        code=normalize_code(data.code),
        discount_type=data.discount_type,
        discount_value=data.discount_value,
        usage_limit=data.usage_limit,
        reserved_uses=0,
        redeemed_uses=0,
        expires_at=data.expires_at,
    )
    session.add(promo)
    try:
        await session.commit()
    except IntegrityError as error:
        await session.rollback()
        raise ConflictError("This promo code already exists for the event") from error
    return promo


async def list_promo_codes(session: AsyncSession, user: User, event_id: int) -> list[PromoCode]:
    await get_event_for_management(session, user, event_id)
    return list(
        await session.scalars(select(PromoCode).where(PromoCode.event_id == event_id).order_by(PromoCode.id))
    )


async def update_promo_code(
    session: AsyncSession, user: User, promo_code_id: int, data: PromoCodeUpdate
) -> PromoCode:
    promo = await session.get(PromoCode, promo_code_id, with_for_update=True)
    if promo is None:
        raise NotFoundError("Promo code not found")
    await get_event_for_management(session, user, promo.event_id)
    if data.usage_limit is not None:
        uses_so_far = promo.reserved_uses + promo.redeemed_uses
        if data.usage_limit < uses_so_far:
            raise ConflictError(f"Usage limit cannot be lower than uses so far ({uses_so_far})")
        promo.usage_limit = data.usage_limit
    if data.is_active is not None:
        promo.is_active = data.is_active
    await session.commit()
    return promo


async def preview_promo(session: AsyncSession, data: PromoPreviewRequest) -> PromoPreviewResponse:
    """Show the discount for a cart without reserving anything (advisory only)."""
    promo = _ensure_promo_usable(await _find_promo(session, data.event_id, data.code), utc_now())

    requested_quantities = {item.ticket_type_id: item.quantity for item in data.items}
    ticket_types = list(
        await session.scalars(
            select(TicketType).where(
                TicketType.id.in_(requested_quantities), TicketType.event_id == data.event_id
            )
        )
    )
    if len(ticket_types) != len(requested_quantities):
        raise NotFoundError("One or more ticket types do not belong to this event")

    subtotal = sum(ticket_type.price * requested_quantities[ticket_type.id] for ticket_type in ticket_types)
    discount = calculate_discount(promo.discount_type, promo.discount_value, subtotal)
    return PromoPreviewResponse(
        code=promo.code,
        discount_type=promo.discount_type,
        discount_value=promo.discount_value,
        subtotal_amount=subtotal,
        discount_amount=discount,
        total_amount=subtotal - discount,
    )
