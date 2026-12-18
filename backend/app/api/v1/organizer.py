from fastapi import APIRouter

from app.api.deps import DbSession, OrganizerOrAdminUser
from app.schemas.event import EventResponse
from app.schemas.report import EventSalesReport, OrganizerDashboard
from app.services import event_service, revenue_service

router = APIRouter(prefix="/organizer", tags=["Organizer"])


@router.get("/events", response_model=list[EventResponse], summary="My events (all statuses)")
async def list_my_events(db_session: DbSession, current_user: OrganizerOrAdminUser):
    return await event_service.list_events_for_organizer(db_session, current_user)


@router.get("/dashboard", response_model=OrganizerDashboard)
async def get_dashboard(db_session: DbSession, current_user: OrganizerOrAdminUser):
    """Tickets sold and earnings (after the platform fee) across all my events."""
    return await revenue_service.get_dashboard(db_session, current_user)


@router.get("/events/{event_id}/report", response_model=EventSalesReport)
async def get_event_report(event_id: int, db_session: DbSession, current_user: OrganizerOrAdminUser):
    """Sales per ticket type, refunds, pending reservations and revenue breakdown for one event."""
    return await revenue_service.get_event_report(db_session, current_user, event_id)
