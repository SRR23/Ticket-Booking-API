"""
Create demo accounts and a sample event (safe to run more than once).

Usage (from backend/, after `alembic upgrade head`):
    python -m scripts.seed

Accounts (password for all: password123):
    admin@ticketing.dev      ADMIN
    organizer@ticketing.dev  ORGANIZER
    customer@ticketing.dev   CUSTOMER
"""

import asyncio
from datetime import timedelta

from sqlalchemy import select

from app.core.time import utc_now
from app.db.session import AsyncSessionLocal, engine
from app.models import Event, User
from app.models.enums import DiscountType, UserRole
from app.schemas.auth import RegisterRequest
from app.schemas.event import EventCreate, TicketTypeCreate
from app.schemas.promo import PromoCodeCreate
from app.services import auth_service, event_service, promo_service

DEMO_PASSWORD = "password123"
DEMO_USERS = [
    ("admin@ticketing.dev", "Platform Admin", UserRole.ADMIN),
    ("organizer@ticketing.dev", "Demo Organizer", UserRole.ORGANIZER),
    ("customer@ticketing.dev", "Demo Customer", UserRole.CUSTOMER),
]


async def get_or_create_user(email: str, full_name: str, role: UserRole) -> User:
    async with AsyncSessionLocal() as session:
        existing = await session.scalar(select(User).where(User.email == email))
        if existing:
            return existing
        # role is passed separately because self-registration can't create ADMINs.
        registration = RegisterRequest(email=email, full_name=full_name, password=DEMO_PASSWORD)
        return await auth_service.register_user(session, registration, role=role)


async def create_demo_event(organizer: User, title: str, starts_in: timedelta, venue: str) -> None:
    async with AsyncSessionLocal() as session:
        if await session.scalar(select(Event).where(Event.title == title)):
            print(f"  event already exists: {title}")
            return
        event = await event_service.create_event(
            session,
            organizer,
            EventCreate(
                title=title,
                description="Live music night. Seed data for the demo.",
                venue=venue,
                starts_at=utc_now() + starts_in,
                ticket_types=[
                    TicketTypeCreate(name="VIP", price=250_000, total_quantity=20),
                    TicketTypeCreate(name="Regular", price=80_000, total_quantity=80),
                ],
            ),
        )
        await event_service.publish_event(session, organizer, event.id)
        await promo_service.create_promo_code(
            session,
            organizer,
            event.id,
            PromoCodeCreate(code="CONCERT20", discount_type=DiscountType.PERCENTAGE, discount_value=20, usage_limit=50),
        )
        print(f"  created event: {title} (promo CONCERT20)")


async def main() -> None:
    print("Seeding users...")
    users = {}
    for email, full_name, role in DEMO_USERS:
        users[role] = await get_or_create_user(email, full_name, role)
        print(f"  {role.value:<9} {email} / {DEMO_PASSWORD}")

    print("Seeding events...")
    organizer = users[UserRole.ORGANIZER]
    await create_demo_event(organizer, "Dhaka Winter Concert 2026", timedelta(days=10), "Bashundhara Convention Hall")
    await create_demo_event(organizer, "Jazz Night (starts in 30h - 50% refund window)", timedelta(hours=30), "Gulshan Club")
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
