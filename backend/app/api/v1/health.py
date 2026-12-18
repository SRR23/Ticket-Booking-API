"""Health check endpoint: confirms the API can reach PostgreSQL and Redis."""

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.session import get_db

router = APIRouter(tags=["Health"])


@router.get("/health", summary="Check API, database and Redis connectivity")
async def health_check(db_session: AsyncSession = Depends(get_db)) -> JSONResponse:
    dependency_status: dict[str, str] = {}

    try:
        await db_session.execute(text("SELECT 1"))
        dependency_status["database"] = "ok"
    except Exception as error:  # noqa: BLE001 - report any failure, don't crash
        dependency_status["database"] = f"error: {error.__class__.__name__}"

    redis_client = Redis.from_url(settings.REDIS_URL)
    try:
        await redis_client.ping()
        dependency_status["redis"] = "ok"
    except Exception as error:  # noqa: BLE001
        dependency_status["redis"] = f"error: {error.__class__.__name__}"
    finally:
        await redis_client.aclose()

    is_healthy = all(state == "ok" for state in dependency_status.values())
    return JSONResponse(
        status_code=status.HTTP_200_OK if is_healthy else status.HTTP_503_SERVICE_UNAVAILABLE,
        content={"status": "ok" if is_healthy else "degraded", **dependency_status},
    )
