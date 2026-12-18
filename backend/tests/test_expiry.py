"""
Reservation expiry. Tests call the same service functions the Celery tasks
call, after moving the booking's deadline into the past.
"""

import asyncio
from datetime import timedelta

from sqlalchemy import update

from app.core.time import utc_now
from app.db.session import AsyncSessionLocal
from app.models import Booking
from app.services import booking_service
from tests.helpers import book, create_promo, create_published_event, get_ticket_type, pay


async def _make_overdue(booking_id: int) -> None:
    async with AsyncSessionLocal() as session:
        await session.execute(
            update(Booking).where(Booking.id == booking_id).values(expires_at=utc_now() - timedelta(seconds=1))
        )
        await session.commit()


async def _sweep() -> int:
    async with AsyncSessionLocal() as session:
        return await booking_service.expire_overdue_bookings(session)


async def _expire_one(booking_id: int) -> bool:
    async with AsyncSessionLocal() as session:
        return await booking_service.expire_booking_if_overdue(session, booking_id)


async def test_expired_booking_restores_inventory_and_promo_use(client, organizer, customer):
    event = await create_published_event(client, organizer)
    ticket_type_id = event["ticket_types"][0]["id"]
    await create_promo(client, organizer, event["id"], code="ONCE", usage_limit=1)
    booking = (await book(client, customer, event["id"], ticket_type_id, quantity=3, promo_code="ONCE")).json()

    await _make_overdue(booking["id"])
    assert await _sweep() == 1

    expired = await client.get(f"/bookings/{booking['id']}", headers=customer)
    assert expired.json()["status"] == "EXPIRED"
    ticket_type = await get_ticket_type(client, event["id"], ticket_type_id)
    assert (ticket_type["available_quantity"], ticket_type["reserved_quantity"]) == (10, 0)
    # The promo use is given back, so the single-use code works again.
    assert (await book(client, customer, event["id"], ticket_type_id, promo_code="ONCE")).status_code == 201


async def test_booking_not_expired_before_deadline(client, organizer, customer):
    event = await create_published_event(client, organizer)
    booking = (await book(client, customer, event["id"], event["ticket_types"][0]["id"])).json()
    assert await _sweep() == 0
    assert await _expire_one(booking["id"]) is False


async def test_expiry_is_idempotent(client, organizer, customer):
    """Task + sweep (or a retried task) running twice must not release seats twice."""
    event = await create_published_event(client, organizer)
    ticket_type_id = event["ticket_types"][0]["id"]
    booking = (await book(client, customer, event["id"], ticket_type_id, quantity=2)).json()
    await _make_overdue(booking["id"])

    results = await asyncio.gather(_expire_one(booking["id"]), _expire_one(booking["id"]), _sweep())

    assert sum(bool(result) for result in results) == 1  # exactly one run did the work
    ticket_type = await get_ticket_type(client, event["id"], ticket_type_id)
    assert (ticket_type["available_quantity"], ticket_type["reserved_quantity"]) == (10, 0)


async def test_payment_after_deadline_is_rejected(client, organizer, customer):
    event = await create_published_event(client, organizer)
    ticket_type_id = event["ticket_types"][0]["id"]
    booking = (await book(client, customer, event["id"], ticket_type_id)).json()
    await _make_overdue(booking["id"])  # worker hasn't run yet

    response = await pay(client, customer, booking["id"])

    assert response.status_code == 409
    assert (await client.get(f"/bookings/{booking['id']}", headers=customer)).json()["status"] == "EXPIRED"
    assert (await get_ticket_type(client, event["id"], ticket_type_id))["available_quantity"] == 10


async def test_paid_booking_is_never_expired(client, organizer, customer):
    event = await create_published_event(client, organizer)
    booking = (await book(client, customer, event["id"], event["ticket_types"][0]["id"])).json()
    await pay(client, customer, booking["id"])
    await _make_overdue(booking["id"])

    assert await _sweep() == 0
    assert (await client.get(f"/bookings/{booking['id']}", headers=customer)).json()["status"] == "CONFIRMED"


async def test_pay_and_expire_race_keeps_inventory_consistent(client, organizer, customer):
    event = await create_published_event(client, organizer)
    ticket_type_id = event["ticket_types"][0]["id"]
    booking = (await book(client, customer, event["id"], ticket_type_id, quantity=2)).json()
    await _make_overdue(booking["id"])

    await asyncio.gather(pay(client, customer, booking["id"]), _expire_one(booking["id"]), _sweep())

    ticket_type = await get_ticket_type(client, event["id"], ticket_type_id)
    assert (await client.get(f"/bookings/{booking['id']}", headers=customer)).json()["status"] == "EXPIRED"
    assert (ticket_type["available_quantity"], ticket_type["reserved_quantity"], ticket_type["sold_quantity"]) == (10, 0, 0)
