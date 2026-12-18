from typing import Annotated

from fastapi import APIRouter, Query, Response, status

from app.api.deps import DbSession, OrganizerOrAdminUser
from app.schemas.event import (
    EventCreate,
    EventResponse,
    EventUpdate,
    TicketTypeCreate,
    TicketTypeResponse,
    TicketTypeUpdate,
)
from app.services import event_cancellation_service, event_service

router = APIRouter(tags=["Events"])


# ----------------------------------------------------------------- public


@router.get("/events", response_model=list[EventResponse], summary="List upcoming published events")
async def list_events(
    db_session: DbSession,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    return await event_service.list_published_events(db_session, limit, offset)


@router.get("/events/{event_id}", response_model=EventResponse, summary="Event details with availability")
async def get_event(event_id: int, db_session: DbSession):
    return await event_service.get_published_event(db_session, event_id)


# ------------------------------------------------------ organizer / admin


@router.post("/events", response_model=EventResponse, status_code=status.HTTP_201_CREATED)
async def create_event(data: EventCreate, db_session: DbSession, current_user: OrganizerOrAdminUser):
    """Creates the event as DRAFT. Publish it once ticket types are set up."""
    return await event_service.create_event(db_session, current_user, data)


@router.patch("/events/{event_id}", response_model=EventResponse)
async def update_event(
    event_id: int, data: EventUpdate, db_session: DbSession, current_user: OrganizerOrAdminUser
):
    return await event_service.update_event(db_session, current_user, event_id, data)


@router.post("/events/{event_id}/publish", response_model=EventResponse)
async def publish_event(event_id: int, db_session: DbSession, current_user: OrganizerOrAdminUser):
    return await event_service.publish_event(db_session, current_user, event_id)


@router.post("/events/{event_id}/cancel", response_model=EventResponse)
async def cancel_event(event_id: int, db_session: DbSession, current_user: OrganizerOrAdminUser):
    """Cancel a published event: pending bookings are cancelled, paid ones refunded 100%."""
    return await event_cancellation_service.cancel_event(db_session, current_user, event_id)


@router.delete("/events/{event_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_event(event_id: int, db_session: DbSession, current_user: OrganizerOrAdminUser):
    """Only DRAFT events can be deleted."""
    await event_service.delete_event(db_session, current_user, event_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/events/{event_id}/ticket-types",
    response_model=TicketTypeResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Ticket Types"],
)
async def add_ticket_type(
    event_id: int, data: TicketTypeCreate, db_session: DbSession, current_user: OrganizerOrAdminUser
):
    return await event_service.add_ticket_type(db_session, current_user, event_id, data)


@router.patch("/ticket-types/{ticket_type_id}", response_model=TicketTypeResponse, tags=["Ticket Types"])
async def update_ticket_type(
    ticket_type_id: int,
    data: TicketTypeUpdate,
    db_session: DbSession,
    current_user: OrganizerOrAdminUser,
):
    """Change price (new bookings only) or capacity (cannot drop below reserved + sold)."""
    return await event_service.update_ticket_type(db_session, current_user, ticket_type_id, data)
