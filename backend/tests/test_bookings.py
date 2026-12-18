from tests.helpers import book, create_published_event, get_ticket_type, pay, register_and_login


async def test_booking_reserves_seats_and_snapshots_prices(client, organizer, customer):
    event = await create_published_event(
        client, organizer, [{"name": "VIP", "price": 150_000, "total_quantity": 5}]
    )
    ticket_type_id = event["ticket_types"][0]["id"]

    response = await book(client, customer, event["id"], ticket_type_id, quantity=2)
    assert response.status_code == 201
    booking = response.json()
    assert booking["status"] == "PENDING"
    assert booking["reference"].startswith("BK-")
    assert booking["total_amount"] == 300_000
    assert booking["items"][0]["unit_price"] == 150_000

    ticket_type = await get_ticket_type(client, event["id"], ticket_type_id)
    assert (ticket_type["available_quantity"], ticket_type["reserved_quantity"]) == (3, 2)

    # A later price change must not affect the existing booking.
    await client.patch(f"/ticket-types/{ticket_type_id}", headers=organizer, json={"price": 999_999})
    unchanged = await client.get(f"/bookings/{booking['id']}", headers=customer)
    assert unchanged.json()["total_amount"] == 300_000


async def test_booking_more_than_available_returns_409(client, organizer, customer):
    event = await create_published_event(client, organizer, [{"name": "VIP", "price": 1000, "total_quantity": 2}])
    response = await book(client, customer, event["id"], event["ticket_types"][0]["id"], quantity=3)
    assert response.status_code == 409


async def test_multi_item_booking_is_all_or_nothing(client, organizer, customer):
    """If one ticket type is sold out, seats of the other must not stay reserved."""
    event = await create_published_event(
        client,
        organizer,
        [
            {"name": "VIP", "price": 5000, "total_quantity": 1},
            {"name": "Regular", "price": 1000, "total_quantity": 10},
        ],
    )
    vip_id, regular_id = (ticket_type["id"] for ticket_type in event["ticket_types"])
    response = await client.post(
        "/bookings",
        headers=customer,
        json={
            "event_id": event["id"],
            "items": [{"ticket_type_id": regular_id, "quantity": 2}, {"ticket_type_id": vip_id, "quantity": 2}],
        },
    )
    assert response.status_code == 409
    regular = await get_ticket_type(client, event["id"], regular_id)
    assert regular["available_quantity"] == 10
    assert regular["reserved_quantity"] == 0


async def test_booking_validation(client, organizer, customer):
    event = await create_published_event(client, organizer)
    ticket_type_id = event["ticket_types"][0]["id"]
    assert (await book(client, customer, event["id"], ticket_type_id, quantity=0)).status_code == 422
    assert (await book(client, customer, event["id"], ticket_type_id, quantity=11)).status_code == 422
    duplicate_items = await client.post(
        "/bookings",
        headers=customer,
        json={
            "event_id": event["id"],
            "items": [{"ticket_type_id": ticket_type_id, "quantity": 1}, {"ticket_type_id": ticket_type_id, "quantity": 1}],
        },
    )
    assert duplicate_items.status_code == 422


async def test_ticket_type_from_another_event_rejected(client, organizer, customer):
    first_event = await create_published_event(client, organizer)
    second_event = await create_published_event(client, organizer)
    response = await book(client, customer, first_event["id"], second_event["ticket_types"][0]["id"])
    assert response.status_code == 409


async def test_payment_confirms_booking_and_marks_seats_sold(client, organizer, customer):
    event = await create_published_event(client, organizer)
    ticket_type_id = event["ticket_types"][0]["id"]
    booking = (await book(client, customer, event["id"], ticket_type_id, quantity=2)).json()

    paid = await pay(client, customer, booking["id"])
    assert paid.status_code == 200
    assert paid.json()["status"] == "CONFIRMED"
    ticket_type = await get_ticket_type(client, event["id"], ticket_type_id)
    assert (ticket_type["available_quantity"], ticket_type["reserved_quantity"], ticket_type["sold_quantity"]) == (8, 0, 2)


async def test_declined_payment_keeps_reservation(client, organizer, customer):
    event = await create_published_event(client, organizer)
    booking = (await book(client, customer, event["id"], event["ticket_types"][0]["id"])).json()
    declined = await client.post(
        f"/bookings/{booking['id']}/pay", headers=customer, json={"simulate_success": False}
    )
    assert declined.status_code == 402
    still_pending = await client.get(f"/bookings/{booking['id']}", headers=customer)
    assert still_pending.json()["status"] == "PENDING"
    assert (await pay(client, customer, booking["id"])).json()["status"] == "CONFIRMED"


async def test_cancel_pending_booking_releases_seats(client, organizer, customer):
    event = await create_published_event(client, organizer)
    ticket_type_id = event["ticket_types"][0]["id"]
    booking = (await book(client, customer, event["id"], ticket_type_id, quantity=4)).json()

    cancelled = await client.post(f"/bookings/{booking['id']}/cancel", headers=customer)
    assert cancelled.json()["status"] == "CANCELLED"
    assert (await get_ticket_type(client, event["id"], ticket_type_id))["available_quantity"] == 10

    assert (await pay(client, customer, booking["id"])).status_code == 409


async def test_customers_cannot_touch_each_others_bookings(client, organizer, customer):
    event = await create_published_event(client, organizer)
    booking = (await book(client, customer, event["id"], event["ticket_types"][0]["id"])).json()
    intruder = await register_and_login(client)

    assert (await client.get(f"/bookings/{booking['id']}", headers=intruder)).status_code == 403
    assert (await pay(client, intruder, booking["id"])).status_code == 403
    assert (await client.post(f"/bookings/{booking['id']}/cancel", headers=intruder)).status_code == 403
    assert (await client.get("/bookings/me", headers=intruder)).json() == []
