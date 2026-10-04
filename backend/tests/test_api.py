from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_quote_plan_a_trip_with_waiting():
    resp = client.post("/pricing/quote", json={"plan": "A", "route_miles": 15, "wait_minutes": 50})
    assert resp.status_code == 200
    assert resp.json() == {
        "trip_cents": 2625,
        "waiting_cents": 4500,
        "total_cents": 7125,
        "trip_included": False,
    }


def test_quote_plan_b_third_trip_is_charged():
    resp = client.post(
        "/pricing/quote", json={"plan": "B", "route_miles": 10, "trips_used_this_period": 2}
    )
    assert resp.json()["trip_cents"] == 1750


def test_quote_rejects_unknown_plan():
    resp = client.post("/pricing/quote", json={"plan": "Z", "route_miles": 10})
    assert resp.status_code == 422


def test_cors_allows_local_website():
    resp = client.options(
        "/pricing/quote",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert resp.status_code == 200
    assert resp.headers["access-control-allow-origin"] == "http://localhost:3000"


def test_cors_rejects_unknown_site():
    resp = client.options(
        "/pricing/quote",
        headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"},
    )
    assert "access-control-allow-origin" not in resp.headers
