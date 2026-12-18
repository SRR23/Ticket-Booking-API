from datetime import timedelta

from sqlalchemy import update

from app.models import User
from app.models.enums import UserRole
from app.services.revenue_service import calculate_platform_fee
from tests.helpers import book, create_promo, create_published_event, pay, register_and_login


def test_platform_fee_is_10_percent_rounded_half_up():
    assert calculate_platform_fee(100_000) == 10_000
    assert calculate_platform_fee(50_000) == 5_000
    assert calculate_platform_fee(105) == 11  # 10.5 -> 11
    assert calculate_platform_fee(104) == 10  # 10.4 -> 10
    assert calculate_platform_fee(0) == 0


async def test_report_counts_only_paid_tickets_and_adjusts_for_refunds(client, organizer):
    """
    Brief's example: 1000 paid, 50% refunded -> 500 retained, 50 fee, 450 earnings
    (in paisa: 100_000 -> 50_000 retained, 5_000 fee, 45_000 earnings).
    """
    event = await create_published_event(
        client,
        organizer,
        [{"name": "VIP", "price": 100_000, "total_quantity": 10}, {"name": "Regular", "price": 40_000, "total_quantity": 50}],
        starts_in=timedelta(hours=30),  # inside the 50% refund window
    )
    vip_id, regular_id = (ticket_type["id"] for ticket_type in event["ticket_types"])

    refunding_customer = await register_and_login(client)
    refunded_booking = (await book(client, refunding_customer, event["id"], vip_id)).json()
    await pay(client, refunding_customer, refunded_booking["id"])
    await client.post(f"/bookings/{refunded_booking['id']}/refund", headers=refunding_customer)

    paying_customer = await register_and_login(client)
    paid_booking = (await book(client, paying_customer, event["id"], regular_id, quantity=2)).json()
    await pay(client, paying_customer, paid_booking["id"])

    pending_customer = await register_and_login(client)
    await book(client, pending_customer, event["id"], regular_id, quantity=3)  # never paid

    report = (await client.get(f"/organizer/events/{event['id']}/report", headers=organizer)).json()

    assert report["tickets_sold"] == 2  # pending and refunded tickets don't count
    assert report["tickets_reserved"] == 3
    assert report["tickets_refunded"] == 1
    assert report["pending_bookings"] == 1
    assert report["revenue"] == {
        "gross_revenue": 180_000,  # 100_000 VIP + 80_000 Regular
        "refunded_amount": 50_000,  # 50% of the VIP ticket
        "retained_revenue": 130_000,
        "platform_fee_percent": 10,
        "platform_fee": 13_000,
        "organizer_earnings": 117_000,
    }


async def test_revenue_uses_discounted_amount(client, organizer, customer):
    event = await create_published_event(client, organizer, [{"name": "VIP", "price": 100_000, "total_quantity": 10}])
    await create_promo(client, organizer, event["id"], code="HALF", discount_value=50)
    booking = (await book(client, customer, event["id"], event["ticket_types"][0]["id"], promo_code="HALF")).json()
    await pay(client, customer, booking["id"])

    report = (await client.get(f"/organizer/events/{event['id']}/report", headers=organizer)).json()
    assert report["revenue"]["gross_revenue"] == 50_000
    assert report["revenue"]["organizer_earnings"] == 45_000


async def test_dashboard_totals_only_include_own_events(client, organizer, customer):
    own_event = await create_published_event(client, organizer)
    booking = (await book(client, customer, own_event["id"], own_event["ticket_types"][0]["id"])).json()
    await pay(client, customer, booking["id"])

    other_organizer = await register_and_login(client, "ORGANIZER")
    other_event = await create_published_event(client, other_organizer)
    other_booking = (await book(client, customer, other_event["id"], other_event["ticket_types"][0]["id"])).json()
    await pay(client, customer, other_booking["id"])

    dashboard = (await client.get("/organizer/dashboard", headers=organizer)).json()
    assert dashboard["total_events"] == 1
    assert dashboard["tickets_sold"] == 1
    assert dashboard["revenue"]["gross_revenue"] == 100_000
    assert dashboard["revenue"]["organizer_earnings"] == 90_000


async def test_admin_dashboard_spans_all_organizers(client, organizer, customer, db_session):
    for organizer_headers in (organizer, await register_and_login(client, "ORGANIZER")):
        event = await create_published_event(client, organizer_headers)
        booking = (await book(client, customer, event["id"], event["ticket_types"][0]["id"])).json()
        await pay(client, customer, booking["id"])

    # Admins can't self-register, so promote a fresh account directly (as scripts/create_admin.py does).
    admin_headers = await register_and_login(client, "CUSTOMER")
    admin_id = (await client.get("/auth/me", headers=admin_headers)).json()["id"]
    await db_session.execute(update(User).where(User.id == admin_id).values(role=UserRole.ADMIN))
    await db_session.commit()

    dashboard = (await client.get("/organizer/dashboard", headers=admin_headers)).json()
    assert dashboard["total_events"] == 2
    assert dashboard["revenue"]["gross_revenue"] == 200_000
    assert dashboard["revenue"]["platform_fee"] == 20_000
    assert len({event_report["organizer_id"] for event_report in dashboard["events"]}) == 2
    assert all(event_report["organizer_name"] == "Test User" for event_report in dashboard["events"])
