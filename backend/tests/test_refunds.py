from datetime import timedelta

import pytest

from app.services.refund_service import calculate_refund_amount, calculate_refund_percent
from tests.helpers import book, create_published_event, get_ticket_type, pay


@pytest.mark.parametrize(
    ("hours_until_event", "expected_percent"),
    [(200, 100), (48, 100), (47.9, 50), (30, 50), (24, 50), (23.9, 0), (1, 0)],
)
def test_refund_policy_tiers(hours_until_event, expected_percent):
    assert calculate_refund_percent(hours_until_event) == expected_percent


def test_refund_amount_rounds_down_to_minor_unit():
    assert calculate_refund_amount(160_000, 50) == 80_000
    assert calculate_refund_amount(999, 50) == 499


async def _paid_booking(client, organizer, customer, starts_in: timedelta, quantity: int = 2):
    event = await create_published_event(
        client, organizer, [{"name": "VIP", "price": 100_000, "total_quantity": 10}], starts_in=starts_in
    )
    ticket_type_id = event["ticket_types"][0]["id"]
    booking = (await book(client, customer, event["id"], ticket_type_id, quantity=quantity)).json()
    assert (await pay(client, customer, booking["id"])).status_code == 200
    return event, ticket_type_id, booking


async def test_full_refund_more_than_48h_before_event(client, organizer, customer):
    event, ticket_type_id, booking = await _paid_booking(client, organizer, customer, timedelta(days=5))

    quote = (await client.get(f"/bookings/{booking['id']}/refund-quote", headers=customer)).json()
    assert (quote["is_refundable"], quote["refund_percent"], quote["refund_amount"]) == (True, 100, 200_000)

    response = await client.post(f"/bookings/{booking['id']}/refund", headers=customer)
    assert response.status_code == 200
    refunded = response.json()
    assert refunded["status"] == "REFUNDED"
    assert (refunded["refund"]["amount"], refunded["refund"]["refund_percent"]) == (200_000, 100)
    # Seats go back on sale.
    ticket_type = await get_ticket_type(client, event["id"], ticket_type_id)
    assert (ticket_type["available_quantity"], ticket_type["sold_quantity"]) == (10, 0)


async def test_half_refund_between_24_and_48h(client, organizer, customer):
    _, _, booking = await _paid_booking(client, organizer, customer, timedelta(hours=30))
    response = await client.post(f"/bookings/{booking['id']}/refund", headers=customer)
    assert response.status_code == 200
    assert (response.json()["refund"]["amount"], response.json()["refund"]["refund_percent"]) == (100_000, 50)


async def test_no_refund_within_24h(client, organizer, customer):
    _, _, booking = await _paid_booking(client, organizer, customer, timedelta(hours=10))
    quote = (await client.get(f"/bookings/{booking['id']}/refund-quote", headers=customer)).json()
    assert quote["is_refundable"] is False

    response = await client.post(f"/bookings/{booking['id']}/refund", headers=customer)
    assert response.status_code == 400
    assert (await client.get(f"/bookings/{booking['id']}", headers=customer)).json()["status"] == "CONFIRMED"


async def test_cannot_refund_twice_or_refund_unpaid(client, organizer, customer):
    event, ticket_type_id, booking = await _paid_booking(client, organizer, customer, timedelta(days=5))
    assert (await client.post(f"/bookings/{booking['id']}/refund", headers=customer)).status_code == 200
    assert (await client.post(f"/bookings/{booking['id']}/refund", headers=customer)).status_code == 409

    unpaid = (await book(client, customer, event["id"], ticket_type_id)).json()
    assert (await client.post(f"/bookings/{unpaid['id']}/refund", headers=customer)).status_code == 409


async def test_event_cancellation_refunds_everyone_and_cancels_pending(client, organizer, customer):
    # Only 10h left: a customer refund would be 0%, but cancellation always refunds 100%.
    event, ticket_type_id, paid_booking = await _paid_booking(client, organizer, customer, timedelta(hours=10))
    pending_booking = (await book(client, customer, event["id"], ticket_type_id, quantity=3)).json()

    cancelled = await client.post(f"/events/{event['id']}/cancel", headers=organizer)
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "CANCELLED"

    paid_after = (await client.get(f"/bookings/{paid_booking['id']}", headers=customer)).json()
    assert paid_after["status"] == "REFUNDED"
    assert (paid_after["refund"]["refund_percent"], paid_after["refund"]["reason"]) == (100, "EVENT_CANCELLED")
    assert paid_after["refund"]["amount"] == paid_booking["total_amount"]

    pending_after = (await client.get(f"/bookings/{pending_booking['id']}", headers=customer)).json()
    assert pending_after["status"] == "CANCELLED"

    # Event is no longer bookable, and cancelling again is a harmless no-op.
    assert (await book(client, customer, event["id"], ticket_type_id)).status_code == 404
    assert (await client.post(f"/events/{event['id']}/cancel", headers=organizer)).status_code == 200
