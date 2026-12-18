"""Registration, login and token refresh."""

import asyncio

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AuthenticationError, ConflictError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.models import User
from app.models.enums import UserRole
from app.schemas.auth import RegisterRequest, TokenResponse


def _issue_tokens(user: User) -> TokenResponse:
    return TokenResponse(
        access_token=create_access_token(user.id),
        refresh_token=create_refresh_token(user.id),
    )


async def register_user(
    session: AsyncSession, data: RegisterRequest, role: UserRole | None = None
) -> User:
    # bcrypt is deliberately slow (CPU-bound); run it in a thread so it doesn't
    # block the event loop and stall every other request.
    hashed_password = await asyncio.to_thread(hash_password, data.password)
    user = User(
        email=data.email.lower(),
        full_name=data.full_name.strip(),
        hashed_password=hashed_password,
        role=role or data.role,
    )
    session.add(user)
    try:
        await session.commit()
    except IntegrityError as error:
        # Relying on the UNIQUE constraint (not a prior SELECT) is race-free.
        await session.rollback()
        raise ConflictError("An account with this email already exists") from error
    return user


async def authenticate(session: AsyncSession, email: str, password: str) -> TokenResponse:
    user = await session.scalar(select(User).where(User.email == email.lower()))
    # Same error for "no such user" and "wrong password" to avoid leaking which emails exist.
    if user is None or not await asyncio.to_thread(verify_password, password, user.hashed_password):
        raise AuthenticationError("Incorrect email or password")
    if not user.is_active:
        raise AuthenticationError("Account is disabled")
    return _issue_tokens(user)


async def refresh_tokens(session: AsyncSession, refresh_token: str) -> TokenResponse:
    user_id = decode_token(refresh_token, expected_type="refresh")
    user = await session.get(User, user_id)
    if user is None or not user.is_active:
        raise AuthenticationError("User not found or disabled")
    return _issue_tokens(user)
