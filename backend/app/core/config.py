"""
Central application settings.

All configuration is read from environment variables (or a local `.env` file)
so the same code runs unchanged in development, tests, and production.
Business rules that the client may want to tune (reservation window, platform
fee) live here too, instead of being hard-coded inside services.
"""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- Application ---
    APP_NAME: str = "Event Ticketing API"
    ENVIRONMENT: str = "development"
    API_V1_PREFIX: str = "/api/v1"
    # Comma-separated list, e.g. "http://localhost:5173,http://127.0.0.1:5173"
    CORS_ORIGINS: str = "http://localhost:5173"

    # --- Database (async driver is required: postgresql+asyncpg://) ---
    DATABASE_URL: str = "postgresql+asyncpg://ticketing:ticketing@localhost:5433/ticketing"
    DATABASE_ECHO_SQL: bool = False

    # --- Redis / Celery ---
    REDIS_URL: str = "redis://localhost:6380/0"
    CELERY_BROKER_URL: str = "redis://localhost:6380/1"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6380/2"

    # --- Authentication (JWT) ---
    JWT_SECRET_KEY: str = Field(default="change-me-in-production", min_length=16)
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    # bcrypt work factor. 12 is a sane production default; tests lower it for speed.
    BCRYPT_ROUNDS: int = Field(default=12, ge=4, le=16)

    # --- Business rules ---
    # How long an unpaid (PENDING) booking holds its seats before it expires.
    BOOKING_RESERVATION_MINUTES: int = Field(default=10, ge=1)
    # Platform fee charged on retained (non-refunded) revenue, in percent.
    PLATFORM_FEE_PERCENT: int = Field(default=10, ge=0, le=100)
    # How often Celery Beat sweeps for PENDING bookings whose time has passed.
    EXPIRY_SWEEP_INTERVAL_SECONDS: int = Field(default=60, ge=5)
    # Upper bound of tickets in one booking, stops one user from hoarding a hall.
    MAX_TICKETS_PER_BOOKING: int = Field(default=10, ge=1)

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Cached so the environment is parsed only once per process."""
    return Settings()


settings = get_settings()
