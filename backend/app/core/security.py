"""
Password hashing (bcrypt) and JWT creation/verification.

Two token types are issued:
    access  - short-lived, sent on every request
    refresh - long-lived, only accepted by /auth/refresh to get a new pair
The "type" claim stops a refresh token from being used as an access token.
"""

from datetime import timedelta
from typing import Literal

import bcrypt
import jwt

from app.core.config import settings
from app.core.exceptions import AuthenticationError
from app.core.time import utc_now

TokenType = Literal["access", "refresh"]


def hash_password(plain_password: str) -> str:
    salt = bcrypt.gensalt(rounds=settings.BCRYPT_ROUNDS)
    return bcrypt.hashpw(plain_password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))


def _create_token(user_id: int, token_type: TokenType, lifetime: timedelta) -> str:
    issued_at = utc_now()
    payload = {
        "sub": str(user_id),
        "type": token_type,
        "iat": issued_at,
        "exp": issued_at + lifetime,
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def create_access_token(user_id: int) -> str:
    return _create_token(user_id, "access", timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES))


def create_refresh_token(user_id: int) -> str:
    return _create_token(user_id, "refresh", timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS))


def decode_token(token: str, expected_type: TokenType) -> int:
    """Validate signature, expiry and token type; return the user id."""
    try:
        payload = jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    except jwt.ExpiredSignatureError as error:
        raise AuthenticationError("Token has expired") from error
    except jwt.InvalidTokenError as error:
        raise AuthenticationError("Invalid token") from error

    if payload.get("type") != expected_type:
        raise AuthenticationError("Wrong token type")
    try:
        return int(payload["sub"])
    except (KeyError, ValueError) as error:
        raise AuthenticationError("Invalid token subject") from error
