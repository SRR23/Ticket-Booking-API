"""
Overbooking proof: many customers hit the same seats at the same moment.

asyncio.gather fires all requests concurrently; each request runs in its own
DB transaction on its own connection, so PostgreSQL really sees them racing.
"""

import asyncio
from collections import Counter

from sqlalchemy import func, select

from app.models import Payment
from tests.helpers import book, create_promo, create_published_event, get_ticket_type, pay, register_and_login

SEATS = 10
CONCURRENT_REQUESTS = 50


async def test_50_concurrent_bookings_never_oversell(client, organizer):
    event = await create_published_event(
        client, organizer, [{"name": "Regular", "price": 1000, "total_quantity": SEATS}]
    )
    ticket_type_id = event["ticket_types"][0]["id"]
    customers = await asyncio.gather(*(register_and_login(client) for _ in range(CONCURRENT_REQUESTS)))

    responses = await asyncio.gather(
        *(book(client, headers, event["id"], ticket_type_id) for headers in customers)
    )
    status_counts = Counter(response.status_code for response in responses)

    assert status_counts == {201: SEATS, 409: CONCURRENT_REQUESTS - SEATS}
    ticket_type = await get_ticket_type(client, event["id"], ticket_type_id)
    assert ticket_type["reserved_quantity"] == SEATS
    assert ticket_type["available_quantity"] == 0


async def test_concurrent_multi_seat_bookings_fill_hall_exactly(client, organizer):
    """60 customers each want 3 seats in a 100-seat hall: at most 33 can win (99 seats)."""
    event = await create_published_event(
        client, organizer, [{"name": "Regular", "price": 1000, "total_quantity": 100}]
    )
    ticket_type_id = event["ticket_types"][0]["id"]
    customers = await asyncio.gather(*(register_and_login(client) for _ in range(60)))

    responses = await asyncio.gather(
        *(book(client, headers, event["id"], ticket_type_id, quantity=3) for headers in customers)
    )
    successful = sum(response.status_code == 201 for response in responses)

    assert successful == 33
    ticket_type = await get_ticket_type(client, event["id"], ticket_type_id)
    assert ticket_type["reserved_quantity"] == 99
    assert ticket_type["available_quantity"] == 1


async def test_concurrent_promo_use_respects_usage_limit(client, organizer):
    event = await create_published_event(
        client, organizer, [{"name": "Regular", "price": 1000, "total_quantity": 100}]
    )
    await create_promo(client, organizer, event["id"], code="LIMITED", usage_limit=5)
    customers = await asyncio.gather(*(register_and_login(client) for _ in range(20)))

    responses = await asyncio.gather(
        *(
            book(client, headers, event["id"], event["ticket_types"][0]["id"], promo_code="LIMITED")
            for headers in customers
        )
    )
    assert Counter(response.status_code for response in responses) == {201: 5, 409: 15}
    # Rejected bookings must not have kept any seats.
    ticket_type = await get_ticket_type(client, event["id"], event["ticket_types"][0]["id"])
    assert ticket_type["reserved_quantity"] == 5


async def test_double_payment_race_charges_once(client, organizer, customer, db_session):
    event = await create_published_event(client, organizer)
    booking = (await book(client, customer, event["id"], event["ticket_types"][0]["id"], quantity=2)).json()

    responses = await asyncio.gather(*(pay(client, customer, booking["id"]) for _ in range(5)))

    assert all(response.status_code == 200 for response in responses)
    payments = await db_session.scalar(select(func.count(Payment.id)).where(Payment.booking_id == booking["id"]))
    assert payments == 1
    ticket_type = await get_ticket_type(client, event["id"], event["ticket_types"][0]["id"])
    assert ticket_type["sold_quantity"] == 2
    assert ticket_type["reserved_quantity"] == 0


async def test_pay_and_cancel_race_has_exactly_one_winner(client, organizer, customer):
    event = await create_published_event(client, organizer)
    ticket_type_id = event["ticket_types"][0]["id"]
    booking = (await book(client, customer, event["id"], ticket_type_id, quantity=2)).json()

    pay_response, cancel_response = await asyncio.gather(
        pay(client, customer, booking["id"]),
        client.post(f"/bookings/{booking['id']}/cancel", headers=customer),
    )

    final_status = (await client.get(f"/bookings/{booking['id']}", headers=customer)).json()["status"]
    ticket_type = await get_ticket_type(client, event["id"], ticket_type_id)
    if final_status == "CONFIRMED":
        assert cancel_response.status_code == 409
        assert (ticket_type["sold_quantity"], ticket_type["available_quantity"]) == (2, 8)
    else:
        assert final_status == "CANCELLED"
        assert pay_response.status_code == 409
        assert (ticket_type["sold_quantity"], ticket_type["available_quantity"]) == (0, 10)
    assert ticket_type["reserved_quantity"] == 0


async def test_more_customers_than_db_pool_still_correct(client, organizer):
    """100 simultaneous requests (more than the connection pool) still sell exactly 25."""
    event = await create_published_event(
        client, organizer, [{"name": "VIP", "price": 1000, "total_quantity": 25}]
    )
    customer_headers = await register_and_login(client)
    ticket_type_id = event["ticket_types"][0]["id"]

    responses = await asyncio.gather(
        *(book(client, customer_headers, event["id"], ticket_type_id) for _ in range(100))
    )
    assert sum(response.status_code == 201 for response in responses) == 25
    assert (await get_ticket_type(client, event["id"], ticket_type_id))["available_quantity"] == 0
