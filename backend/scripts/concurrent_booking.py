"""
Overbooking stress test against a RUNNING API server (real HTTP, real PostgreSQL).

Recreates the client's incident: a 100-seat hall and 120 people trying to
book at the same instant. Every request is prepared first, then all are
released together through a start gate so they truly race.

Usage (from backend/, with the API running on :8000):
    python -m scripts.concurrent_booking
    python -m scripts.concurrent_booking --seats 10 --requests 50
"""

import argparse
import asyncio
import time
import uuid
from collections import Counter
from datetime import datetime, timedelta, timezone

import httpx

PASSWORD = "password123"


async def register_and_login(client: httpx.AsyncClient, email: str, role: str) -> dict[str, str]:
    registered = await client.post(
        "/auth/register",
        json={"email": email, "full_name": "Load Test", "password": PASSWORD, "role": role},
    )
    registered.raise_for_status()
    login = await client.post("/auth/login", data={"username": email, "password": PASSWORD})
    login.raise_for_status()
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


async def main(base_url: str, seats: int, request_count: int, quantity: int) -> None:
    run_id = uuid.uuid4().hex[:8]
    limits = httpx.Limits(max_connections=None, max_keepalive_connections=None)
    async with httpx.AsyncClient(base_url=base_url, timeout=120, limits=limits) as client:
        # 1. Organizer creates and publishes an event with `seats` seats.
        organizer = await register_and_login(client, f"organizer-{run_id}@loadtest.dev", "ORGANIZER")
        created = await client.post(
            "/events",
            headers=organizer,
            json={
                "title": f"Stress Test Concert {run_id}",
                "venue": "Main Hall",
                "starts_at": (datetime.now(timezone.utc) + timedelta(days=7)).isoformat(),
                "ticket_types": [{"name": "Regular", "price": 50_000, "total_quantity": seats}],
            },
        )
        created.raise_for_status()
        event_id = created.json()["id"]
        ticket_type_id = created.json()["ticket_types"][0]["id"]
        (await client.post(f"/events/{event_id}/publish", headers=organizer)).raise_for_status()

        # 2. Prepare one logged-in customer per request (not part of the race).
        print(f"Preparing {request_count} customers...")
        customers = await asyncio.gather(
            *(
                register_and_login(client, f"customer-{run_id}-{number}@loadtest.dev", "CUSTOMER")
                for number in range(request_count)
            )
        )

        # 3. Everyone waits at the gate, then books at the same moment.
        start_gate = asyncio.Event()

        async def attempt_booking(customer_headers: dict[str, str]) -> int:
            await start_gate.wait()
            response = await client.post(
                "/bookings",
                headers=customer_headers,
                json={"event_id": event_id, "items": [{"ticket_type_id": ticket_type_id, "quantity": quantity}]},
            )
            return response.status_code

        booking_tasks = [asyncio.create_task(attempt_booking(headers)) for headers in customers]
        await asyncio.sleep(0.2)  # let every task reach the gate
        started_at = time.perf_counter()
        start_gate.set()
        status_codes = await asyncio.gather(*booking_tasks)
        elapsed_seconds = time.perf_counter() - started_at

        # 4. Verify the database state through the public API.
        ticket_type = (await client.get(f"/events/{event_id}")).json()["ticket_types"][0]

    status_counts = Counter(status_codes)
    successful = status_counts.get(201, 0)
    seats_taken = ticket_type["reserved_quantity"] + ticket_type["sold_quantity"]
    expected_successes = min(request_count, seats // quantity)

    print()
    print("=" * 52)
    print(" CONCURRENT BOOKING TEST")
    print("=" * 52)
    print(f" Seats in hall               : {seats}")
    print(f" Simultaneous requests       : {request_count} x {quantity} ticket(s)")
    print(f" Duration                    : {elapsed_seconds:.2f}s")
    print(f" 201 Created (booked)        : {successful}")
    print(f" 409 Conflict (sold out)     : {status_counts.get(409, 0)}")
    other = {code: total for code, total in status_counts.items() if code not in (201, 409)}
    print(f" Other responses             : {other or 'none'}")
    print(f" Seats reserved/sold in DB   : {seats_taken} / {seats}")
    print(f" Seats still available       : {ticket_type['available_quantity']}")
    print("-" * 52)
    no_overbooking = seats_taken <= seats and seats_taken == successful * quantity
    print(f" Overbooking prevented       : {'YES' if no_overbooking else 'NO  <-- BUG'}")
    print(f" All sellable seats sold     : {'YES' if successful == expected_successes else 'NO'}")
    print("=" * 52)
    if not no_overbooking:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base-url", default="http://localhost:8000/api/v1")
    parser.add_argument("--seats", type=int, default=100)
    parser.add_argument("--requests", type=int, default=120)
    parser.add_argument("--quantity", type=int, default=1, help="tickets per booking request")
    arguments = parser.parse_args()
    asyncio.run(main(arguments.base_url, arguments.seats, arguments.requests, arguments.quantity))
