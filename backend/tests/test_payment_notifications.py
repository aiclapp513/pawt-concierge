"""The client's Payment and Notifications tabs."""

import uuid
from datetime import UTC, date, datetime, timedelta

import pytest

from app.billing import add_month, roll_period
from app.config import settings
from app.models import (
    Address,
    BookingMode,
    Channel,
    Invoice,
    InvoiceStatus,
    Notification,
    Plan,
    Provider,
    ProviderKind,
    Subscription,
    Trip,
    TripStatus,
    WaitMode,
)
from tests.tokens import auth_header, make_token

LOCATION = uuid.UUID(settings.default_location_id)


@pytest.fixture
def plans(db):
    with db() as s:
        for code, fee, trips, waiting in [
            ("A", 2500, 0, False),
            ("B", 4000, 2, False),
            ("C", 5000, None, True),
        ]:
            s.add(
                Plan(
                    location_id=LOCATION,
                    code=code,
                    name=f"Plan {code}",
                    monthly_fee_cents=fee,
                    included_trips_per_month=trips,
                    waiting_included=waiting,
                )
            )
        s.commit()


@pytest.fixture
def headers():
    return auth_header(make_token())


def my_id(client, headers):
    return uuid.UUID(client.get("/me", headers=headers).json()["id"])


@pytest.mark.parametrize(
    ("start", "expected"),
    [
        (datetime(2026, 10, 6, tzinfo=UTC), datetime(2026, 11, 6, tzinfo=UTC)),
        (datetime(2026, 1, 31, tzinfo=UTC), datetime(2026, 2, 28, tzinfo=UTC)),
        (datetime(2026, 12, 15, tzinfo=UTC), datetime(2027, 1, 15, tzinfo=UTC)),
    ],
)
def test_add_month(start, expected):
    assert add_month(start) == expected


def test_billing_period_rolls_forward():
    sub = Subscription(
        current_period_start=datetime(2026, 7, 10, tzinfo=UTC),
        current_period_end=datetime(2026, 8, 10, tzinfo=UTC),
    )
    roll_period(sub, datetime(2026, 10, 6, tzinfo=UTC))
    assert sub.current_period_start == datetime(2026, 9, 10, tzinfo=UTC)
    assert sub.current_period_end == datetime(2026, 10, 10, tzinfo=UTC)


def test_plans_are_listed(client, headers, plans):
    listed = client.get("/plans", headers=headers).json()
    assert [(p["code"], p["monthly_fee_cents"]) for p in listed] == [
        ("A", 2500),
        ("B", 4000),
        ("C", 5000),
    ]
    assert listed[2]["included_trips_per_month"] is None


def test_no_plan_yet(client, headers, plans):
    body = client.get("/me/payment", headers=headers).json()
    assert body == {"subscription": None, "amount_due_cents": 0, "open_invoices": 0}


def test_choose_and_change_plan(client, headers, plans):
    body = client.put("/me/subscription", headers=headers, json={"plan_code": "B"}).json()
    sub = body["subscription"]
    assert sub["plan"]["code"] == "B"
    assert sub["status"] == "active"
    assert sub["autopay"] is True
    assert sub["trips_used_this_period"] == 0
    first_end = sub["current_period_end"]

    body = client.put(
        "/me/subscription", headers=headers, json={"plan_code": "C", "autopay": False}
    ).json()
    assert body["subscription"]["plan"]["code"] == "C"
    assert body["subscription"]["autopay"] is False
    assert body["subscription"]["current_period_end"] == first_end  # Billing date stays.


def test_plan_validation(client, headers, plans):
    assert (
        client.put("/me/subscription", headers=headers, json={"plan_code": "Z"}).status_code == 422
    )
    assert (
        client.put("/me/subscription", headers=headers, json={"autopay": False}).status_code == 422
    )


def test_trips_this_period_and_amount_due(client, headers, plans, db):
    client.put("/me/subscription", headers=headers, json={"plan_code": "B"})
    me = my_id(client, headers)
    pet_id = uuid.UUID(
        client.post("/pets", headers=headers, json={"name": "Max", "species": "Dog"}).json()["id"]
    )
    now = datetime.now(UTC)
    with db() as s:
        home = Address(
            location_id=LOCATION,
            user_id=me,
            label="Home",
            line1="1 Main St",
            city="Mason",
            state="OH",
            zip="45040",
        )
        vet = Provider(location_id=LOCATION, kind=ProviderKind.VET, name="Vet", address="x")
        s.add_all([home, vet])
        s.flush()
        for status, when in [
            (TripStatus.SCHEDULED, now + timedelta(days=2)),  # This period.
            (TripStatus.DELIVERED, now + timedelta(hours=1)),  # This period.
            (TripStatus.CANCELLED, now + timedelta(days=3)),  # Cancelled: not counted.
            (TripStatus.SCHEDULED, now + timedelta(days=40)),  # Next period.
        ]:
            s.add(
                Trip(
                    location_id=LOCATION,
                    client_user_id=me,
                    pet_id=pet_id,
                    provider_id=vet.id,
                    service_type="Checkup",
                    booking_mode=BookingMode.PAWT_BOOKS,
                    wait_mode=WaitMode.WAIT,
                    appointment_at=when,
                    pickup_address_id=home.id,
                    dropoff_address_id=home.id,
                    status=status,
                )
            )
        for status, cents in [(InvoiceStatus.OPEN, 6650), (InvoiceStatus.PAID, 4000)]:
            s.add(
                Invoice(
                    location_id=LOCATION,
                    client_user_id=me,
                    period_start=date(2026, 9, 1),
                    period_end=date(2026, 9, 30),
                    status=status,
                    total_cents=cents,
                )
            )
        s.commit()

    body = client.get("/me/payment", headers=headers).json()
    assert body["subscription"]["trips_used_this_period"] == 2
    assert body["amount_due_cents"] == 6650
    assert body["open_invoices"] == 1


def test_notification_settings_default_and_save(client, headers):
    defaults = client.get("/me/notification-settings", headers=headers).json()
    assert defaults["trip_sms"] is True
    assert defaults["billing_email"] is True
    assert defaults["sms_to_alt_phone"] is False

    saved = client.patch(
        "/me/notification-settings",
        headers=headers,
        json={"trip_email": True, "reminder_sms": False},
    ).json()
    assert saved["trip_email"] is True
    assert saved["reminder_sms"] is False
    assert saved["trip_sms"] is True
    again = client.get("/me/notification-settings", headers=headers).json()
    assert again == saved

    client.patch("/me/notification-settings", headers=headers, json={"sms_to_alt_phone": True})
    assert client.get("/me/notification-settings", headers=headers).json()["trip_email"] is True


def test_notification_settings_are_per_client(client, headers):
    client.patch("/me/notification-settings", headers=headers, json={"trip_sms": False})
    bob = auth_header(make_token(email="bob@example.com"))
    assert client.get("/me/notification-settings", headers=bob).json()["trip_sms"] is True


def test_notification_history(client, headers, db):
    me = my_id(client, headers)
    bob = auth_header(make_token(email="bob@example.com"))
    bob_id = my_id(client, bob)
    with db() as s:
        s.add_all(
            [
                Notification(
                    location_id=LOCATION,
                    user_id=me,
                    channel=Channel.SMS,
                    body="PAWT: Max has been picked up.",
                    status="sent",
                ),
                Notification(
                    location_id=LOCATION, user_id=bob_id, channel=Channel.EMAIL, body="Bob's"
                ),
            ]
        )
        s.commit()
    mine = client.get("/notifications", headers=headers).json()
    assert [n["body"] for n in mine] == ["PAWT: Max has been picked up."]
    assert mine[0]["channel"] == "sms"


def test_tabs_need_sign_in(client):
    for path in ["/plans", "/me/payment", "/me/notification-settings", "/notifications"]:
        assert client.get(path).status_code == 401
