"""
Event and ticket-type management.

Ownership rule used everywhere: an ORGANIZER may manage only the events they
created; an ADMIN may manage any event.
"""

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BusinessRuleError, ConflictError, NotFoundError, PermissionDeniedError
from app.core.time import utc_now
from app.models import Event, TicketType, User
from app.models.enums import EventStatus, UserRole
from app.schemas.event import EventCreate, EventUpdate, TicketTypeCreate, TicketTypeUpdate


def ensure_can_manage_event(user: User, event: Event) -> None:
    if user.role != UserRole.ADMIN and event.organizer_id != user.id:
        raise PermissionDeniedError("You can only manage your own events")


def _new_ticket_type(data: TicketTypeCreate) -> TicketType:
    """A fresh ticket type: every seat starts in the 'available' bucket."""
    return TicketType(
        name=data.name.strip(),
        price=data.price,
        total_quantity=data.total_quantity,
        available_quantity=data.total_quantity,
        reserved_quantity=0,
        sold_quantity=0,
    )


async def get_event_for_management(
    session: AsyncSession, user: User, event_id: int, lock_for_update: bool = False
) -> Event:
    query = select(Event).where(Event.id == event_id)
    if lock_for_update:
        query = query.with_for_update()
    event = await session.scalar(query)
    if event is None:
        raise NotFoundError("Event not found")
    ensure_can_manage_event(user, event)
    return event


# ---------------------------------------------------------------- public reads


async def list_published_events(session: AsyncSession, limit: int, offset: int) -> list[Event]:
    """Upcoming published events, soonest first."""
    query = (
        select(Event)
        .where(Event.status == EventStatus.PUBLISHED, Event.starts_at > utc_now())
        .order_by(Event.starts_at, Event.id)
        .limit(limit)
        .offset(offset)
    )
    return list(await session.scalars(query))


async def get_published_event(session: AsyncSession, event_id: int) -> Event:
    event = await session.get(Event, event_id)
    # Drafts are hidden from the public: respond as if they don't exist.
    if event is None or event.status == EventStatus.DRAFT:
        raise NotFoundError("Event not found")
    return event


async def list_events_for_organizer(session: AsyncSession, user: User) -> list[Event]:
    """All of the organizer's events (any status). Admins see every event."""
    query = select(Event).order_by(Event.starts_at.desc(), Event.id.desc())
    if user.role != UserRole.ADMIN:
        query = query.where(Event.organizer_id == user.id)
    return list(await session.scalars(query))


# ------------------------------------------------------------ event lifecycle


async def create_event(session: AsyncSession, organizer: User, data: EventCreate) -> Event:
    event = Event(
        organizer_id=organizer.id,
        title=data.title.strip(),
        description=data.description,
        venue=data.venue.strip(),
        starts_at=data.starts_at,
        status=EventStatus.DRAFT,
        ticket_types=[_new_ticket_type(ticket_type) for ticket_type in data.ticket_types],
    )
    session.add(event)
    await session.commit()
    return event


async def update_event(session: AsyncSession, user: User, event_id: int, data: EventUpdate) -> Event:
    event = await get_event_for_management(session, user, event_id, lock_for_update=True)
    if event.status == EventStatus.CANCELLED:
        raise BusinessRuleError("Cancelled events cannot be edited")
    for field_name, new_value in data.model_dump(exclude_unset=True).items():
        setattr(event, field_name, new_value)
    await session.commit()
    return event


async def publish_event(session: AsyncSession, user: User, event_id: int) -> Event:
    event = await get_event_for_management(session, user, event_id, lock_for_update=True)
    if event.status != EventStatus.DRAFT:
        raise ConflictError(f"Only draft events can be published (current status: {event.status.value})")
    if not event.ticket_types:
        raise BusinessRuleError("Add at least one ticket type before publishing")
    if event.starts_at <= utc_now():
        raise BusinessRuleError("Cannot publish an event that has already started")
    event.status = EventStatus.PUBLISHED
    await session.commit()
    return event


async def delete_event(session: AsyncSession, user: User, event_id: int) -> None:
    """Only drafts can be deleted: a published event may already have bookings."""
    event = await get_event_for_management(session, user, event_id, lock_for_update=True)
    if event.status != EventStatus.DRAFT:
        raise ConflictError("Only draft events can be deleted; cancel a published event instead")
    await session.delete(event)
    await session.commit()


# ---------------------------------------------------------------- ticket types


async def add_ticket_type(
    session: AsyncSession, user: User, event_id: int, data: TicketTypeCreate
) -> TicketType:
    event = await get_event_for_management(session, user, event_id, lock_for_update=True)
    if event.status == EventStatus.CANCELLED:
        raise BusinessRuleError("Cannot add ticket types to a cancelled event")
    ticket_type = _new_ticket_type(data)
    ticket_type.event_id = event.id
    session.add(ticket_type)
    try:
        await session.commit()
    except IntegrityError as error:
        await session.rollback()
        raise ConflictError("A ticket type with this name already exists for the event") from error
    return ticket_type


async def update_ticket_type(
    session: AsyncSession, user: User, ticket_type_id: int, data: TicketTypeUpdate
) -> TicketType:
    ticket_type = await session.get(TicketType, ticket_type_id)
    if ticket_type is None:
        raise NotFoundError("Ticket type not found")
    event = await get_event_for_management(session, user, ticket_type.event_id)
    if event.status == EventStatus.CANCELLED:
        raise BusinessRuleError("Cannot edit ticket types of a cancelled event")

    new_values: dict = {}
    conditions = [TicketType.id == ticket_type_id]
    if data.price is not None:
        new_values["price"] = data.price
    if data.total_quantity is not None:
        # Capacity change is applied relative to the *current* row values inside
        # one UPDATE, so it can't race with concurrent bookings. Seats already
        # reserved or sold can never be removed.
        capacity_change = data.total_quantity - TicketType.total_quantity
        new_values["total_quantity"] = data.total_quantity
        new_values["available_quantity"] = TicketType.available_quantity + capacity_change
        conditions.append(TicketType.available_quantity + capacity_change >= 0)
    if not new_values:
        return ticket_type

    result = await session.execute(
        update(TicketType)
        .where(*conditions)
        .values(**new_values)
        .returning(TicketType.id)
        .execution_options(synchronize_session=False)
    )
    if result.scalar_one_or_none() is None:
        await session.rollback()
        raise ConflictError("Cannot reduce capacity below the number of reserved and sold seats")
    await session.commit()
    await session.refresh(ticket_type)
    return ticket_type
