"""
Celery tasks that expire unpaid bookings.

Two layers, both idempotent (they lock the booking and re-check its status):
1. expire_booking         - scheduled per booking, runs right after its deadline.
2. expire_overdue_bookings - Celery Beat sweep every minute; catches anything
                             the first layer missed (worker restart, Redis blip).

Celery tasks are synchronous, so each run starts its own event loop with
asyncio.run() and a pool-less engine (asyncpg connections are bound to the
event loop that created them and can't be reused across runs).
"""

import asyncio
from collections.abc import Awaitable, Callable
from typing import TypeVar

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.celery_app import celery_app
from app.db.session import create_worker_engine
from app.services import booking_service
from app.tasks.scheduling import EXPIRE_BOOKING_TASK, EXPIRE_OVERDUE_BOOKINGS_TASK

ResultType = TypeVar("ResultType")


def _run_with_session(work: Callable[[AsyncSession], Awaitable[ResultType]]) -> ResultType:
    async def runner() -> ResultType:
        engine = create_worker_engine()
        try:
            session_factory = async_sessionmaker(engine, expire_on_commit=False)
            async with session_factory() as session:
                return await work(session)
        finally:
            await engine.dispose()

    return asyncio.run(runner())


@celery_app.task(
    name=EXPIRE_BOOKING_TASK,
    autoretry_for=(Exception,),
    retry_backoff=True,
    max_retries=5,
)
def expire_booking(booking_id: int) -> bool:
    return _run_with_session(lambda session: booking_service.expire_booking_if_overdue(session, booking_id))


@celery_app.task(name=EXPIRE_OVERDUE_BOOKINGS_TASK)
def expire_overdue_bookings() -> int:
    return _run_with_session(booking_service.expire_overdue_bookings)
