"""Aggregates every v1 feature router under a single APIRouter."""

from fastapi import APIRouter

from app.api.v1 import auth, bookings, events, health, organizer, promos

api_v1_router = APIRouter()
api_v1_router.include_router(health.router)
api_v1_router.include_router(auth.router)
api_v1_router.include_router(events.router)
api_v1_router.include_router(promos.router)
api_v1_router.include_router(bookings.router)
api_v1_router.include_router(organizer.router)
