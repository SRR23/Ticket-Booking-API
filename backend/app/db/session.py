"""
Async database engine and session factory.

- The API process uses one pooled engine for its whole lifetime.
- Celery workers run each task inside a fresh `asyncio.run()` event loop, and
  asyncpg connections cannot be shared across event loops. Workers must
  therefore use `create_worker_engine()` (NullPool) instead of the pooled engine.
"""

from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

from app.core.config import settings

engine: AsyncEngine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DATABASE_ECHO_SQL,
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
)

# expire_on_commit=False lets us read attributes of committed objects
# (e.g. to build a response) without triggering an implicit async reload.
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)


def create_worker_engine() -> AsyncEngine:
    """Engine without a connection pool, safe to use inside a short-lived event loop."""
    return create_async_engine(settings.DATABASE_URL, poolclass=NullPool)


async def get_db() -> AsyncIterator[AsyncSession]:
    """FastAPI dependency: one session per request, always closed afterwards."""
    async with AsyncSessionLocal() as session:
        yield session
