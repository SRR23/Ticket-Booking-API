"""Small API helpers shared by the tests (kept out of conftest on purpose)."""

from datetime import datetime, timedelta, timezone
from itertools import count

import httpx

API = "/api/v1"
PASSWORD = "password123"
_unique_number = count(1)


async def register_and_login(client: httpx.AsyncClient, role: str = "CUSTOMER") -> dict[str, str]:
    """Create a fresh user and return Authorization headers for it."""
    email = f"{role.lower()}{next(_unique_number)}@example.com"
    response = await client.post(
        "/auth/register",
        json={"email": email, "full_name": "Test User", "password": PASSWORD, "role": role},
    )
    assert response.status_code == 201, response.text
    login = await client.post("/auth/login", data={"username": email, "password": PASSWORD})
    assert login.status_code == 200, login.text
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


async def create_published_event(
    client: httpx.AsyncClient,
    organizer_headers: dict[str, str],
    ticket_types: list[dict] | None = None,
    starts_in: timedelta = timedelta(days=7),
) -> dict:
    """Create + publish an event; returns the event JSON (with ticket types)."""
    ticket_types = ticket_types or [{"name": "Regular", "price": 100_000, "total_quantity": 10}]
    response = await client.post(
        "/events",
        headers=organizer_headers,
        json={
            "title": "Concert Night",
            "venue": "City Hall",
            "starts_at": (datetime.now(timezone.utc) + starts_in).isoformat(),
            "ticket_types": ticket_types,
        },
    )
    assert response.status_code == 201, response.text
    event_id = response.json()["id"]
    published = await client.post(f"/events/{event_id}/publish", headers=organizer_headers)
    assert published.status_code == 200, published.text
    return published.json()


async def create_promo(
    client: httpx.AsyncClient, organizer_headers: dict[str, str], event_id: int, **overrides
) -> dict:
    payload = {"code": "SAVE20", "discount_type": "PERCENTAGE", "discount_value": 20, "usage_limit": 5}
    payload.update(overrides)
    response = await client.post(f"/events/{event_id}/promo-codes", headers=organizer_headers, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


async def book(
    client: httpx.AsyncClient,
    customer_headers: dict[str, str],
    event_id: int,
    ticket_type_id: int,
    quantity: int = 1,
    promo_code: str | None = None,
) -> httpx.Response:
    payload = {"event_id": event_id, "items": [{"ticket_type_id": ticket_type_id, "quantity": quantity}]}
    if promo_code:
        payload["promo_code"] = promo_code
    return await client.post("/bookings", headers=customer_headers, json=payload)


async def pay(client: httpx.AsyncClient, customer_headers: dict[str, str], booking_id: int) -> httpx.Response:
    return await client.post(f"/bookings/{booking_id}/pay", headers=customer_headers, json={})


async def get_ticket_type(client: httpx.AsyncClient, event_id: int, ticket_type_id: int) -> dict:
    event = (await client.get(f"/events/{event_id}")).json()
    return next(ticket_type for ticket_type in event["ticket_types"] if ticket_type["id"] == ticket_type_id)
