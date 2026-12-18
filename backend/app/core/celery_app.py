"""
Celery application used for background work (booking expiration).

Redis is only the message broker here. Ticket inventory never lives in Redis;
PostgreSQL stays the single source of truth, so a Redis outage can delay
expirations but can never cause overbooking.
"""

from celery import Celery

from app.core.config import settings

celery_app = Celery(
    "event_ticketing",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    # Task modules are registered here as they are implemented.
    include=[],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    # Acknowledge a task only after it finishes, so a worker crash mid-task
    # causes a retry instead of a silently lost expiration.
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    # Periodic jobs (e.g. the expired-booking sweep) are added here later.
    beat_schedule={},
)
