import asyncio
from datetime import datetime, timedelta, timezone

from app.models.enums import DiscountType
from app.services.promo_service import calculate_discount
from tests.helpers import book, create_promo, create_published_event, pay


def test_discount_calculation():
    assert calculate_discount(DiscountType.PERCENTAGE, 20, 200_000) == 40_000
    assert calculate_discount(DiscountType.FIXED, 5_000, 200_000) == 5_000
    # Never more than the subtotal.
    assert calculate_discount(DiscountType.FIXED, 500_000, 200_000) == 200_000
    assert calculate_discount(DiscountType.PERCENTAGE, 100, 1_234) == 1_234


async def test_valid_promo_applies_discount_case_insensitively(client, organizer, customer):
    event = await create_published_event(client, organizer, [{"name": "VIP", "price": 100_000, "total_quantity": 10}])
    await create_promo(client, organizer, event["id"], code="Concert20", discount_value=20)

    response = await book(client, customer, event["id"], event["ticket_types"][0]["id"], quantity=2, promo_code="concert20")

    assert response.status_code == 201
    booking = response.json()
    assert (booking["subtotal_amount"], booking["discount_amount"], booking["total_amount"]) == (200_000, 40_000, 160_000)
    assert booking["applied_promo_code"] == "CONCERT20"


async def test_preview_matches_booking_without_reserving(client, organizer, customer):
    event = await create_published_event(client, organizer, [{"name": "VIP", "price": 100_000, "total_quantity": 10}])
    await create_promo(client, organizer, event["id"], code="FLAT", discount_type="FIXED", discount_value=30_000, usage_limit=1)

    preview = await client.post(
        "/promo-codes/preview",
        headers=customer,
        json={"event_id": event["id"], "code": "FLAT", "items": [{"ticket_type_id": event["ticket_types"][0]["id"], "quantity": 1}]},
    )
    assert preview.json()["total_amount"] == 70_000
    # Preview didn't consume the single use.
    assert (await book(client, customer, event["id"], event["ticket_types"][0]["id"], promo_code="FLAT")).status_code == 201


async def test_exhausted_promo_rejected_and_booking_not_created(client, organizer, customer):
    event = await create_published_event(client, organizer)
    ticket_type_id = event["ticket_types"][0]["id"]
    await create_promo(client, organizer, event["id"], code="ONE", usage_limit=1)

    assert (await book(client, customer, event["id"], ticket_type_id, promo_code="ONE")).status_code == 201
    second = await book(client, customer, event["id"], ticket_type_id, promo_code="ONE")
    assert second.status_code == 409
    assert len((await client.get("/bookings/me", headers=customer)).json()) == 1


async def test_invalid_inactive_and_expired_promos(client, organizer, customer):
    event = await create_published_event(client, organizer)
    ticket_type_id = event["ticket_types"][0]["id"]

    assert (await book(client, customer, event["id"], ticket_type_id, promo_code="NOPE")).status_code == 404

    promo = await create_promo(client, organizer, event["id"], code="PAUSED")
    await client.patch(f"/promo-codes/{promo['id']}", headers=organizer, json={"is_active": False})
    assert (await book(client, customer, event["id"], ticket_type_id, promo_code="PAUSED")).status_code == 400

    soon = (datetime.now(timezone.utc) + timedelta(seconds=1)).isoformat()
    await create_promo(client, organizer, event["id"], code="SHORT", expires_at=soon)
    await asyncio.sleep(1.2)
    assert (await book(client, customer, event["id"], ticket_type_id, promo_code="SHORT")).status_code == 400


async def test_promo_use_counted_on_payment_and_not_restored_on_refund(client, organizer, customer):
    event = await create_published_event(client, organizer)
    ticket_type_id = event["ticket_types"][0]["id"]
    promo = await create_promo(client, organizer, event["id"], code="REUSE", usage_limit=1)

    booking = (await book(client, customer, event["id"], ticket_type_id, promo_code="REUSE")).json()
    await pay(client, customer, booking["id"])
    assert (await client.post(f"/bookings/{booking['id']}/refund", headers=customer)).status_code == 200

    promos = (await client.get(f"/events/{event['id']}/promo-codes", headers=organizer)).json()
    reuse = next(item for item in promos if item["id"] == promo["id"])
    assert (reuse["reserved_uses"], reuse["redeemed_uses"], reuse["remaining_uses"]) == (0, 1, 0)
    assert (await book(client, customer, event["id"], ticket_type_id, promo_code="REUSE")).status_code == 409


async def test_percentage_over_100_rejected(client, organizer):
    event = await create_published_event(client, organizer)
    response = await client.post(
        f"/events/{event['id']}/promo-codes",
        headers=organizer,
        json={"code": "TOOMUCH", "discount_type": "PERCENTAGE", "discount_value": 150, "usage_limit": 1},
    )
    assert response.status_code == 422
