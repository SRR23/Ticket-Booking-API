from datetime import datetime, timedelta, timezone

from tests.helpers import book, create_published_event


def _future(days: int = 7) -> str:
    return (datetime.now(timezone.utc) + timedelta(days=days)).isoformat()


async def test_draft_is_hidden_until_published(client, organizer):
    created = await client.post(
        "/events",
        headers=organizer,
        json={
            "title": "Draft Show",
            "venue": "Hall",
            "starts_at": _future(),
            "ticket_types": [{"name": "VIP", "price": 500_000, "total_quantity": 5}],
        },
    )
    assert created.status_code == 201
    event_id = created.json()["id"]
    assert created.json()["status"] == "DRAFT"

    assert (await client.get(f"/events/{event_id}")).status_code == 404
    assert (await client.get("/events")).json() == []

    assert (await client.post(f"/events/{event_id}/publish", headers=organizer)).status_code == 200
    assert [event["id"] for event in (await client.get("/events")).json()] == [event_id]


async def test_cannot_publish_without_ticket_types(client, organizer):
    created = await client.post(
        "/events", headers=organizer, json={"title": "Empty", "venue": "Hall", "starts_at": _future()}
    )
    response = await client.post(f"/events/{created.json()['id']}/publish", headers=organizer)
    assert response.status_code == 400


async def test_validation_rejects_bad_input(client, organizer):
    past = await client.post(
        "/events", headers=organizer, json={"title": "Past", "venue": "Hall", "starts_at": "2020-01-01T00:00:00Z"}
    )
    assert past.status_code == 422

    negative_price = await client.post(
        "/events",
        headers=organizer,
        json={
            "title": "Neg",
            "venue": "Hall",
            "starts_at": _future(),
            "ticket_types": [{"name": "VIP", "price": -1, "total_quantity": 5}],
        },
    )
    assert negative_price.status_code == 422


async def test_capacity_cannot_drop_below_reserved_and_sold(client, organizer, customer):
    event = await create_published_event(
        client, organizer, [{"name": "Regular", "price": 1000, "total_quantity": 5}]
    )
    ticket_type_id = event["ticket_types"][0]["id"]
    assert (await book(client, customer, event["id"], ticket_type_id, quantity=3)).status_code == 201

    too_small = await client.patch(f"/ticket-types/{ticket_type_id}", headers=organizer, json={"total_quantity": 2})
    assert too_small.status_code == 409

    grown = await client.patch(f"/ticket-types/{ticket_type_id}", headers=organizer, json={"total_quantity": 8})
    assert grown.status_code == 200
    assert grown.json()["available_quantity"] == 5  # 8 total - 3 reserved
    assert grown.json()["reserved_quantity"] == 3


async def test_only_drafts_can_be_deleted(client, organizer):
    event = await create_published_event(client, organizer)
    assert (await client.delete(f"/events/{event['id']}", headers=organizer)).status_code == 409
