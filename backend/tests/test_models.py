from datetime import UTC, datetime, timedelta

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.db import Base
from app.models import (
    Address,
    BookingMode,
    Location,
    Membership,
    Pet,
    Plan,
    Provider,
    ProviderKind,
    Role,
    Trip,
    TripEvent,
    TripStatus,
    User,
    WaitMode,
)


def make_session() -> Session:
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    return Session(engine)


def test_trip_round_trip_through_database():
    with make_session() as s:
        mason = Location(
            name="PAWT Mason", base_address="Mason, OH", base_lat=39.36, base_lng=-84.31
        )
        s.add(mason)
        s.flush()

        client = User(full_name="Sample Client", phone="+15135550100")
        s.add(client)
        s.flush()
        s.add(Membership(user_id=client.id, location_id=mason.id, role=Role.CLIENT))

        home = Address(
            location_id=mason.id,
            user_id=client.id,
            line1="1 Main St",
            city="Mason",
            state="OH",
            zip="45040",
        )
        pet = Pet(location_id=mason.id, owner_user_id=client.id, name="Max", species="dog")
        groomer = Provider(
            location_id=mason.id,
            kind=ProviderKind.GROOMER,
            name="Sample Groomer",
            address="2 Oak Ave, Mason, OH",
        )
        s.add_all([home, pet, groomer])
        s.add(
            Plan(
                location_id=mason.id,
                code="B",
                name="Plan B",
                monthly_fee_cents=4000,
                included_trips_per_month=2,
            )
        )
        s.flush()

        trip = Trip(
            location_id=mason.id,
            client_user_id=client.id,
            pet_id=pet.id,
            provider_id=groomer.id,
            service_type="Nail trim",
            booking_mode=BookingMode.PAWT_BOOKS,
            wait_mode=WaitMode.WAIT,
            pickup_address_id=home.id,
            dropoff_address_id=home.id,
            appointment_at=datetime.now(UTC) + timedelta(days=1),
        )
        s.add(trip)
        s.flush()
        s.add(TripEvent(location_id=mason.id, trip_id=trip.id, status=TripStatus.REQUESTED))
        s.commit()

        loaded = s.scalars(select(Trip)).one()
        assert loaded.status == TripStatus.REQUESTED
        assert loaded.location_id == mason.id
        assert [e.status for e in loaded.events] == [TripStatus.REQUESTED]


def test_every_business_table_is_location_scoped():
    unscoped = {"locations", "users", "memberships"}
    for table in Base.metadata.sorted_tables:
        if table.name in unscoped:
            continue
        assert "location_id" in table.c, f"{table.name} is missing location_id"
