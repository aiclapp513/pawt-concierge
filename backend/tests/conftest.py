import uuid
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app import auth, geo
from app.config import settings
from app.db import Base, get_session
from app.main import app
from app.models import Location, Plan
from tests.tokens import FakeJWKSClient


@pytest.fixture
def db() -> Iterator[sessionmaker[Session]]:
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as s:
        s.add(
            Location(
                id=uuid.UUID(settings.default_location_id),
                name="PAWT Mason",
                base_address="Mason, OH 45040",
                base_lat=39.36,
                base_lng=-84.31,
            )
        )
        s.commit()
    yield factory
    engine.dispose()


class FakeMaps(geo.OpenStreetMap):
    """Known points, a fixed driving distance, and switches to simulate outages."""

    def __init__(self):
        self.points = {
            "123 Main St, Mason, OH 45040": geo.Point(39.36, -84.31),
            "100 Reading Rd, Mason, OH": geo.Point(39.33, -84.39),
            "9 Far Away Rd, Columbus, OH 43215": geo.Point(39.96, -83.0),
        }
        self.suggestions = [
            geo.Suggestion(None, "6200 Snider Rd", "Mason", "OH", "45040", 39.375, -84.268),
            geo.Suggestion(
                "Mason Animal Hospital", "100 Reading Rd", "Mason", "OH", "45040", 39.33, -84.39
            ),
            geo.Suggestion(None, "100 Main St", "Mason", "TX", "76856", 30.75, -99.23),
            geo.Suggestion(None, "Reflections Way", "Mason", "OH", "45040", 39.35, -84.33),
        ]
        self.places_by_id: dict[str, geo.Suggestion] = {}
        # Addresses whose street is on the map but not the house number.
        self.street_only: set[str] = set()
        self.route_miles = 12.4
        self.routing_down = False
        self.offline = False
        self.lookups = 0

    def lookup(self, address, near=None, within_miles=0):
        self.lookups += 1
        if self.offline:
            raise geo.MapsUnavailable
        found = self.points.get(address)
        if found is None or (near and geo.straight_line_miles(near, found) > within_miles):
            return None
        exact = address not in self.street_only
        return geo.Match(point=found, label=f"{address} (on the map)", exact=exact)

    def suggest(self, text, near, within_miles=None, limit=5, session=None):
        self.lookups += 1
        if self.offline:
            raise geo.MapsUnavailable
        words = text.lower().split()
        if geo.house_number(text) and len(words) > 1:
            words = words[1:]  # Like Photon, still match a street whose number isn't known.
        found = [
            s for s in self.suggestions if all(w in f"{s.name} {s.address}".lower() for w in words)
        ]
        if within_miles is not None:
            found = [
                s
                for s in found
                if geo.straight_line_miles(near, geo.Point(s.lat, s.lng)) <= within_miles
            ]
        return found[:limit]

    def details(self, place_id, session=None):
        self.lookups += 1
        return self.places_by_id.get(place_id)

    def route(self, stops):
        if self.routing_down:
            legs = zip(stops, stops[1:], strict=False)
            miles = sum(geo.straight_line_miles(a, b) for a, b in legs) * geo.ROAD_FACTOR
            return geo.Route(miles=round(miles, 1), approximate=True)
        return geo.Route(miles=self.route_miles, approximate=False)


@pytest.fixture
def maps() -> FakeMaps:
    """Every test gets a fake map, so nothing calls OpenStreetMap."""
    return FakeMaps()


@pytest.fixture
def client(
    db: sessionmaker[Session], maps: FakeMaps, monkeypatch: pytest.MonkeyPatch
) -> Iterator[TestClient]:
    def session_override() -> Iterator[Session]:
        with db() as s:
            yield s

    monkeypatch.setattr(auth, "jwks_client", lambda: FakeJWKSClient())
    app.dependency_overrides[get_session] = session_override
    app.dependency_overrides[geo.get_maps] = lambda: maps
    yield TestClient(app)
    app.dependency_overrides.clear()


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
                    location_id=uuid.UUID(settings.default_location_id),
                    code=code,
                    name=f"Plan {code}",
                    monthly_fee_cents=fee,
                    included_trips_per_month=trips,
                    waiting_included=waiting,
                )
            )
        s.commit()
