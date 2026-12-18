from typing import Annotated

from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm

from app.api.deps import CurrentUser, DbSession
from app.schemas.auth import RefreshRequest, RegisterRequest, TokenResponse, UserResponse
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(data: RegisterRequest, db_session: DbSession):
    """Create a CUSTOMER (default) or ORGANIZER account."""
    return await auth_service.register_user(db_session, data)


@router.post("/login", response_model=TokenResponse)
async def login(
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()], db_session: DbSession
):
    """OAuth2 password flow: send `username` (= email) and `password` as form data."""
    return await auth_service.authenticate(db_session, form_data.username, form_data.password)


@router.post("/refresh", response_model=TokenResponse)
async def refresh(data: RefreshRequest, db_session: DbSession):
    return await auth_service.refresh_tokens(db_session, data.refresh_token)


@router.get("/me", response_model=UserResponse)
async def read_current_user(current_user: CurrentUser):
    return current_user
