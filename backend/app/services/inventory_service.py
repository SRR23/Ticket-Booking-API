"""
Seat inventory moves. THIS IS WHERE OVERBOOKING IS PREVENTED.

Every function is a single conditional UPDATE. PostgreSQL row-locks the
ticket_type row for the UPDATE, so concurrent transactions touching the same
ticket type are serialised, and the WHERE condition is re-checked against the
latest committed row. A request that would oversell simply matches zero rows.

Why not "SELECT, check in Python, then UPDATE"? Two requests could both read
available=1, both pass the check and both decrement -> overbooking. Doing the
check inside the UPDATE removes that read-then-write gap.

The CHECK constraints on ticket_types are a second safety net: even a buggy
UPDATE elsewhere cannot make the counters inconsistent.
"""

from dataclasses import dataclass

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError
from app.models import TicketType


@dataclass(frozen=True)
class ReservedSeats:
    """Price/name captured in the same statement that reserved the seats."""

    ticket_type_id: int
    ticket_type_name: str
    unit_price: int
    quantity: int


class InventoryInvariantError(RuntimeError):
    """A seat move that should always succeed did not: indicates a bug, never user error."""


async def reserve_seats(
    session: AsyncSession, ticket_type_id: int, event_id: int, quantity: int
) -> ReservedSeats:
    """available -> reserved. Raises ConflictError if not enough seats are left."""
    result = await session.execute(
        update(TicketType)
        .where(
            TicketType.id == ticket_type_id,
            TicketType.event_id == event_id,
            TicketType.available_quantity >= quantity,
        )
        .values(
            available_quantity=TicketType.available_quantity - quantity,
            reserved_quantity=TicketType.reserved_quantity + quantity,
        )
        .returning(TicketType.name, TicketType.price)
        .execution_options(synchronize_session=False)
    )
    reserved_row = result.one_or_none()
    if reserved_row is None:
        raise ConflictError("Not enough tickets available for the selected ticket type")
    return ReservedSeats(
        ticket_type_id=ticket_type_id,
        ticket_type_name=reserved_row.name,
        unit_price=reserved_row.price,
        quantity=quantity,
    )


async def _move_seats(
    session: AsyncSession,
    ticket_type_id: int,
    quantity: int,
    source_column: str,
    destination_column: str,
) -> None:
    """Move `quantity` seats between two buckets; the source must hold enough."""
    source = getattr(TicketType, source_column)
    destination = getattr(TicketType, destination_column)
    result = await session.execute(
        update(TicketType)
        .where(TicketType.id == ticket_type_id, source >= quantity)
        .values({source: source - quantity, destination: destination + quantity})
        .returning(TicketType.id)
        .execution_options(synchronize_session=False)
    )
    if result.scalar_one_or_none() is None:
        raise InventoryInvariantError(
            f"Cannot move {quantity} seats {source_column} -> {destination_column} "
            f"for ticket type {ticket_type_id}"
        )


async def release_reserved_seats(session: AsyncSession, ticket_type_id: int, quantity: int) -> None:
    """reserved -> available (booking expired or cancelled before payment)."""
    await _move_seats(session, ticket_type_id, quantity, "reserved_quantity", "available_quantity")


async def mark_reserved_as_sold(session: AsyncSession, ticket_type_id: int, quantity: int) -> None:
    """reserved -> sold (payment succeeded)."""
    await _move_seats(session, ticket_type_id, quantity, "reserved_quantity", "sold_quantity")


async def return_sold_seats(session: AsyncSession, ticket_type_id: int, quantity: int) -> None:
    """sold -> available (booking refunded; seats go back on sale)."""
    await _move_seats(session, ticket_type_id, quantity, "sold_quantity", "available_quantity")
