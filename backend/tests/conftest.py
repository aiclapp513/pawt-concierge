import uuid
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app import auth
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


@pytest.fixture
def client(db: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    def session_override() -> Iterator[Session]:
        with db() as s:
            yield s

    monkeypatch.setattr(auth, "jwks_client", lambda: FakeJWKSClient())
    app.dependency_overrides[get_session] = session_override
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
