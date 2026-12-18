from fastapi import APIRouter

from app.api.deps import DbSession, OrganizerOrAdminUser
from app.schemas.event import EventResponse
from app.services import event_service

router = APIRouter(prefix="/organizer", tags=["Organizer"])


@router.get("/events", response_model=list[EventResponse], summary="My events (all statuses)")
async def list_my_events(db_session: DbSession, current_user: OrganizerOrAdminUser):
    return await event_service.list_events_for_organizer(db_session, current_user)
