from fastapi import APIRouter, status

from app.api.deps import CustomerUser, DbSession
from app.schemas.booking import BookingCreate, BookingResponse, PaymentRequest
from app.services import booking_service

router = APIRouter(prefix="/bookings", tags=["Bookings"])


@router.post("", response_model=BookingResponse, status_code=status.HTTP_201_CREATED)
async def create_booking(data: BookingCreate, db_session: DbSession, current_user: CustomerUser):
    """
    Reserve seats for 10 minutes (configurable). Returns **409** when there
    aren't enough seats left or the promo code's usage limit is reached.
    """
    return await booking_service.create_booking(db_session, current_user, data)


@router.get("/me", response_model=list[BookingResponse], summary="My bookings")
async def list_my_bookings(db_session: DbSession, current_user: CustomerUser):
    return await booking_service.list_bookings_for_user(db_session, current_user)


@router.get("/{booking_id}", response_model=BookingResponse)
async def get_booking(booking_id: int, db_session: DbSession, current_user: CustomerUser):
    return await booking_service.get_booking_for_user(db_session, current_user, booking_id)


@router.post("/{booking_id}/pay", response_model=BookingResponse)
async def pay_for_booking(
    booking_id: int, payment: PaymentRequest, db_session: DbSession, current_user: CustomerUser
):
    """
    Simulated payment. Idempotent: paying twice never charges twice.
    **409** if the reservation expired, **402** if the (simulated) payment is declined.
    """
    return await booking_service.pay_for_booking(db_session, current_user, booking_id, payment)


@router.post("/{booking_id}/cancel", response_model=BookingResponse)
async def cancel_booking(booking_id: int, db_session: DbSession, current_user: CustomerUser):
    """Cancel an unpaid booking and release its seats immediately."""
    return await booking_service.cancel_booking(db_session, current_user, booking_id)
