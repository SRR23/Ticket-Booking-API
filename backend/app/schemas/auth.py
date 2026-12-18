from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.enums import UserRole


class RegisterRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    # bcrypt only uses the first 72 bytes, so the length is capped well below that.
    password: str = Field(min_length=8, max_length=64)
    # ADMIN accounts can't be self-registered; they are created by the seed script.
    role: Literal[UserRole.CUSTOMER, UserRole.ORGANIZER] = UserRole.CUSTOMER


class RefreshRequest(BaseModel):
    refresh_token: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    full_name: str
    role: UserRole
    is_active: bool
    created_at: datetime
