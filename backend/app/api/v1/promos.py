from fastapi import APIRouter, status

from app.api.deps import CurrentUser, DbSession, OrganizerOrAdminUser
from app.schemas.booking import PromoPreviewRequest
from app.schemas.promo import (
    PromoCodeCreate,
    PromoCodeResponse,
    PromoCodeUpdate,
    PromoPreviewResponse,
)
from app.services import promo_service

router = APIRouter(tags=["Promo Codes"])


@router.post(
    "/events/{event_id}/promo-codes",
    response_model=PromoCodeResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_promo_code(
    event_id: int, data: PromoCodeCreate, db_session: DbSession, current_user: OrganizerOrAdminUser
):
    return await promo_service.create_promo_code(db_session, current_user, event_id, data)


@router.get("/events/{event_id}/promo-codes", response_model=list[PromoCodeResponse])
async def list_promo_codes(event_id: int, db_session: DbSession, current_user: OrganizerOrAdminUser):
    return await promo_service.list_promo_codes(db_session, current_user, event_id)


@router.patch("/promo-codes/{promo_code_id}", response_model=PromoCodeResponse)
async def update_promo_code(
    promo_code_id: int, data: PromoCodeUpdate, db_session: DbSession, current_user: OrganizerOrAdminUser
):
    """Deactivate/reactivate a code or change its usage limit."""
    return await promo_service.update_promo_code(db_session, current_user, promo_code_id, data)


@router.post("/promo-codes/preview", response_model=PromoPreviewResponse)
async def preview_promo_code(data: PromoPreviewRequest, db_session: DbSession, _: CurrentUser):
    """Show the discount a code would give for a cart. Does not reserve a use."""
    return await promo_service.preview_promo(db_session, data)
