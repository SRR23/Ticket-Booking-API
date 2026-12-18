"""
Shared FastAPI dependencies: database session, current user, role checks.

Authentication (who are you?) is get_current_user.
Authorization  (are you allowed?) is require_roles + ownership checks in services.
"""

from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import AuthenticationError, PermissionDeniedError
from app.core.security import decode_token
from app.db.session import get_db
from app.models import User
from app.models.enums import UserRole

# tokenUrl powers the "Authorize" button in Swagger UI.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{settings.API_V1_PREFIX}/auth/login")

DbSession = Annotated[AsyncSession, Depends(get_db)]


async def get_current_user(
    db_session: DbSession, token: Annotated[str, Depends(oauth2_scheme)]
) -> User:
    user_id = decode_token(token, expected_type="access")
    user = await db_session.get(User, user_id)
    if user is None or not user.is_active:
        raise AuthenticationError("User not found or disabled")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_roles(*allowed_roles: UserRole) -> Callable[..., Awaitable[User]]:
    """Dependency factory: `Depends(require_roles(UserRole.ORGANIZER))`."""

    async def role_checker(current_user: CurrentUser) -> User:
        if current_user.role not in allowed_roles:
            raise PermissionDeniedError("You do not have permission to perform this action")
        return current_user

    return role_checker


CustomerUser = Annotated[User, Depends(require_roles(UserRole.CUSTOMER))]
OrganizerOrAdminUser = Annotated[User, Depends(require_roles(UserRole.ORGANIZER, UserRole.ADMIN))]
