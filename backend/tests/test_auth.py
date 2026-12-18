from tests.helpers import PASSWORD, create_published_event, register_and_login


async def test_register_login_and_me(client):
    register = await client.post(
        "/auth/register",
        json={"email": "Alice@Example.com", "full_name": "Alice", "password": PASSWORD},
    )
    assert register.status_code == 201
    assert register.json()["email"] == "alice@example.com"  # normalised
    assert register.json()["role"] == "CUSTOMER"
    assert "hashed_password" not in register.json()

    login = await client.post("/auth/login", data={"username": "alice@example.com", "password": PASSWORD})
    assert login.status_code == 200
    tokens = login.json()

    me = await client.get("/auth/me", headers={"Authorization": f"Bearer {tokens['access_token']}"})
    assert me.status_code == 200
    assert me.json()["email"] == "alice@example.com"

    refreshed = await client.post("/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert refreshed.status_code == 200


async def test_duplicate_email_rejected(client):
    payload = {"email": "bob@example.com", "full_name": "Bob", "password": PASSWORD}
    assert (await client.post("/auth/register", json=payload)).status_code == 201
    duplicate = await client.post("/auth/register", json={**payload, "email": "BOB@example.com"})
    assert duplicate.status_code == 409


async def test_cannot_self_register_as_admin(client):
    response = await client.post(
        "/auth/register",
        json={"email": "evil@example.com", "full_name": "Evil", "password": PASSWORD, "role": "ADMIN"},
    )
    assert response.status_code == 422


async def test_wrong_password_and_invalid_tokens_rejected(client):
    await register_and_login(client)
    wrong = await client.post("/auth/login", data={"username": "customer1@example.com", "password": "nope-nope"})
    assert wrong.status_code == 401

    assert (await client.get("/auth/me")).status_code == 401
    garbage = await client.get("/auth/me", headers={"Authorization": "Bearer not-a-jwt"})
    assert garbage.status_code == 401


async def test_refresh_token_cannot_be_used_as_access_token(client):
    await client.post(
        "/auth/register", json={"email": "carol@example.com", "full_name": "Carol", "password": PASSWORD}
    )
    tokens = (await client.post("/auth/login", data={"username": "carol@example.com", "password": PASSWORD})).json()
    response = await client.get("/auth/me", headers={"Authorization": f"Bearer {tokens['refresh_token']}"})
    assert response.status_code == 401


async def test_customer_cannot_create_event(client, customer):
    response = await client.post(
        "/events",
        headers=customer,
        json={"title": "Nope", "venue": "Hall", "starts_at": "2099-01-01T00:00:00Z"},
    )
    assert response.status_code == 403


async def test_organizer_cannot_book_tickets(client, organizer):
    event = await create_published_event(client, organizer)
    response = await client.post(
        "/bookings",
        headers=organizer,
        json={"event_id": event["id"], "items": [{"ticket_type_id": event["ticket_types"][0]["id"], "quantity": 1}]},
    )
    assert response.status_code == 403


async def test_organizer_cannot_manage_or_view_another_organizers_event(client, organizer):
    event = await create_published_event(client, organizer)
    other_organizer = await register_and_login(client, "ORGANIZER")

    edit = await client.patch(f"/events/{event['id']}", headers=other_organizer, json={"title": "Hijacked"})
    assert edit.status_code == 403
    report = await client.get(f"/organizer/events/{event['id']}/report", headers=other_organizer)
    assert report.status_code == 403
    cancel = await client.post(f"/events/{event['id']}/cancel", headers=other_organizer)
    assert cancel.status_code == 403
