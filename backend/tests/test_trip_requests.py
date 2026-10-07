"""Requesting a trip: the price estimate, the request itself, and cancelling."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app import geo
from app.main import app
from app.models import TripEvent, TripStatus
from tests.tokens import auth_header, make_token

HOME = {"line1": "123 Main St", "city": "Mason", "state": "OH", "zip": "45040"}
VET = {"kind": "vet", "name": "Mason Animal Hospital", "address": "100 Reading Rd, Mason, OH"}


class FakeMaps(geo.OpenStreetMap):
    """Known points, a fixed driving distance, and a switch to simulate an outage."""

    def __init__(self):
        self.points = {
            "123 Main St, Mason, OH 45040": geo.Point(39.36, -84.31),
            VET["address"]: geo.Point(39.33, -84.39),
            "Far Away Rd, Columbus, OH": geo.Point(39.96, -83.0),
        }
        self.route_miles = 12.4
        self.routing_down = False
        self.lookups = 0

    def geocode(self, address, near=None, within_miles=0):
        self.lookups += 1
        found = self.points.get(address)
        if found and near and geo.straight_line_miles(near, found) > within_miles:
            return None
        return found

    def route(self, stops):
        if self.routing_down:
            legs = zip(stops, stops[1:], strict=False)
            miles = sum(geo.straight_line_miles(a, b) for a, b in legs) * geo.ROAD_FACTOR
            return geo.Route(miles=round(miles, 1), approximate=True)
        return geo.Route(miles=self.route_miles, approximate=False)


@pytest.fixture
def maps():
    fake = FakeMaps()
    app.dependency_overrides[geo.get_maps] = lambda: fake
    yield fake
    app.dependency_overrides.pop(geo.get_maps, None)


@pytest.fixture
def headers():
    return auth_header(make_token())


@pytest.fixture
def ready(client, headers, plans, maps):
    """A client with a plan, a home address, a pet and a saved vet."""
    client.put("/me/subscription", headers=headers, json={"plan_code": "A"})
    client.put("/me/address", headers=headers, json=HOME)
    pet = client.post("/pets", headers=headers, json={"name": "Max", "species": "Dog"}).json()
    place = client.post("/places", headers=headers, json=VET).json()
    return {"pet_id": pet["id"], "place_id": place["id"]}


def later(days=3):
    return (datetime.now(UTC) + timedelta(days=days)).replace(microsecond=0).isoformat()


def request(ready, **overrides):
    body = {
        "pet_id": ready["pet_id"],
        "place_id": ready["place_id"],
        "service_type": "Annual checkup",
        "booking_mode": "client_booked",
        "appointment_at": later(),
        "wait_mode": "wait",
        "notes": "Nervous in cars",
    }
    return {**body, **overrides}


def test_estimate_on_plan_a(client, headers, ready):
    est = client.post(
        "/trips/estimate", headers=headers, json={"place_id": ready["place_id"]}
    ).json()
    assert est["plan_code"] == "A"
    assert est["route_miles"] == 12.4
    assert est["approximate"] is False
    assert est["trip_included"] is False
    assert est["trip_cents"] == 2170  # 12.4 mi x $1.75
    assert est["wait_first_block_cents"] == 1500
    assert est["outside_service_area"] is False


def test_plan_b_includes_two_trips_then_charges(client, headers, ready):
    client.put("/me/subscription", headers=headers, json={"plan_code": "B"})
    for _ in range(2):
        est = client.post("/trips/estimate", headers=headers, json={"place_id": ready["place_id"]})
        assert est.json()["trip_included"] is True
        assert est.json()["trip_cents"] == 0
        assert client.post("/trips", headers=headers, json=request(ready)).status_code == 201
    est = client.post(
        "/trips/estimate", headers=headers, json={"place_id": ready["place_id"]}
    ).json()
    assert est["trips_used_this_period"] == 2
    assert est["trip_included"] is False
    assert est["trip_cents"] == 2170


def test_plan_c_includes_everything(client, headers, ready):
    client.put("/me/subscription", headers=headers, json={"plan_code": "C"})
    est = client.post(
        "/trips/estimate", headers=headers, json={"place_id": ready["place_id"]}
    ).json()
    assert est["trip_included"] is True
    assert est["waiting_included"] is True


def test_map_points_are_looked_up_once(client, headers, ready, maps):
    for _ in range(3):
        client.post("/trips/estimate", headers=headers, json={"place_id": ready["place_id"]})
    assert maps.lookups == 2  # Home and the vet, then saved.


def test_estimate_when_routing_is_down_is_approximate(client, headers, ready, maps):
    maps.routing_down = True
    est = client.post(
        "/trips/estimate", headers=headers, json={"place_id": ready["place_id"]}
    ).json()
    assert est["approximate"] is True
    assert est["route_miles"] > 0
    assert est["trip_cents"] > 0


def test_estimate_when_an_address_cant_be_found(client, headers, ready):
    odd = client.post(
        "/places", headers=headers, json={**VET, "name": "Mystery Vet", "address": "Nowhere"}
    ).json()
    est = client.post("/trips/estimate", headers=headers, json={"place_id": odd["id"]}).json()
    assert est["route_miles"] is None
    assert est["trip_cents"] is None  # PAWT confirms the price instead.


def test_places_are_only_found_near_pawt(client, headers, ready, maps):
    # "Mason" alone used to match a Mason in another state, about 1,200 miles away.
    maps.points["Mason"] = geo.Point(30.75, -99.23)  # Mason, Texas.
    far = client.post(
        "/places", headers=headers, json={**VET, "name": "Mason Vet", "address": "Mason"}
    ).json()
    est = client.post("/trips/estimate", headers=headers, json={"place_id": far["id"]}).json()
    assert est["route_miles"] is None
    assert est["trip_cents"] is None


def test_a_wrong_saved_point_is_looked_up_again(client, headers, ready, maps, db):
    from app.models import Provider

    with db() as s:
        vet = s.scalars(select(Provider)).one()
        vet.lat, vet.lng = 30.75, -99.23  # Saved before places were limited to nearby.
        s.commit()
    est = client.post(
        "/trips/estimate", headers=headers, json={"place_id": ready["place_id"]}
    ).json()
    assert est["route_miles"] == 12.4
    with db() as s:
        assert s.scalars(select(Provider)).one().lat == 39.33


def test_changing_a_place_address_looks_it_up_again(client, headers, ready, maps):
    client.post("/trips/estimate", headers=headers, json={"place_id": ready["place_id"]})
    maps.points["200 Main St, Mason, OH"] = geo.Point(39.35, -84.30)
    client.patch(
        f"/places/{ready['place_id']}", headers=headers, json={"address": "200 Main St, Mason, OH"}
    )
    before = maps.lookups
    client.post("/trips/estimate", headers=headers, json={"place_id": ready["place_id"]})
    assert maps.lookups == before + 1


def test_home_outside_service_area_is_flagged(client, headers, ready, maps):
    maps.points["9 Far Away Rd, Columbus, OH 43215"] = maps.points["Far Away Rd, Columbus, OH"]
    client.put(
        "/me/address",
        headers=headers,
        json={"line1": "9 Far Away Rd", "city": "Columbus", "state": "OH", "zip": "43215"},
    )
    est = client.post(
        "/trips/estimate", headers=headers, json={"place_id": ready["place_id"]}
    ).json()
    assert est["outside_service_area"] is True


def test_estimate_needs_a_plan_and_home_address(client, headers, plans, maps):
    place = client.post("/places", headers=headers, json=VET).json()
    resp = client.post("/trips/estimate", headers=headers, json={"place_id": place["id"]})
    assert resp.status_code == 422
    assert "plan" in resp.json()["detail"]

    client.put("/me/subscription", headers=headers, json={"plan_code": "A"})
    resp = client.post("/trips/estimate", headers=headers, json={"place_id": place["id"]})
    assert resp.status_code == 422
    assert "home address" in resp.json()["detail"]


def test_request_a_trip_i_already_booked(client, headers, ready, db):
    resp = client.post("/trips", headers=headers, json=request(ready))
    assert resp.status_code == 201, resp.text
    trip = resp.json()
    assert trip["status"] == "requested"
    assert trip["stage"] == "upcoming"
    assert trip["provider_name"] == VET["name"]
    assert trip["route_miles"] == 12.4
    assert trip["notes"] == "Nervous in cars"
    assert trip["can_cancel"] is True
    assert [t["id"] for t in client.get("/trips", headers=headers).json()] == [trip["id"]]
    with db() as s:
        events = s.scalars(select(TripEvent)).all()
        assert [e.status for e in events] == [TripStatus.REQUESTED]


def test_request_a_trip_pawt_books(client, headers, ready):
    tomorrow = (datetime.now(UTC) + timedelta(days=1)).date().isoformat()
    body = request(
        ready,
        booking_mode="pawt_books",
        appointment_at=None,
        wait_mode="drop_and_return",
        preferred_windows=[
            {"date": tomorrow, "time_of_day": "morning"},
            {"date": tomorrow, "time_of_day": "afternoon"},
        ],
    )
    trip = client.post("/trips", headers=headers, json=body).json()
    assert trip["appointment_at"] is None
    assert [w["time_of_day"] for w in trip["preferred_windows"]] == ["morning", "afternoon"]
    assert trip["wait_mode"] == "drop_and_return"


@pytest.mark.parametrize(
    "overrides",
    [
        {"appointment_at": None},  # Already booked but no time.
        {"appointment_at": "2020-01-01T10:00:00Z"},  # In the past.
        {"booking_mode": "pawt_books", "preferred_windows": []},
        {
            "booking_mode": "pawt_books",
            "preferred_windows": [{"date": "2020-01-01", "time_of_day": "morning"}],
        },
        {
            "booking_mode": "pawt_books",
            "preferred_windows": [{"date": "2030-01-01", "time_of_day": "midnight"}],
        },
        {"service_type": "  "},
        {"wait_mode": "sleepover"},
        {"notes": "x" * 1001},
    ],
)
def test_request_validation(client, headers, ready, overrides):
    assert (
        client.post("/trips", headers=headers, json=request(ready, **overrides)).status_code == 422
    )


def test_cancel_a_trip(client, headers, ready, db):
    trip = client.post("/trips", headers=headers, json=request(ready)).json()
    resp = client.post(f"/trips/{trip['id']}/cancel", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["status"] == "cancelled"
    assert resp.json()["stage"] == "past"
    assert resp.json()["can_cancel"] is False
    assert client.post(f"/trips/{trip['id']}/cancel", headers=headers).status_code == 409


def test_trips_after_pickup_cant_be_cancelled_online(client, headers, ready, db):
    from app.models import Trip

    trip = client.post("/trips", headers=headers, json=request(ready)).json()
    with db() as s:
        s.scalars(select(Trip)).one().status = TripStatus.PICKED_UP
        s.commit()
    assert client.post(f"/trips/{trip['id']}/cancel", headers=headers).status_code == 409


def test_clients_cant_use_each_others_pets_places_or_trips(client, headers, ready, maps):
    bob = auth_header(make_token(email="bob@example.com"))
    client.put("/me/subscription", headers=bob, json={"plan_code": "A"})
    client.put("/me/address", headers=bob, json=HOME)
    bob_pet = client.post("/pets", headers=bob, json={"name": "Rex", "species": "Dog"}).json()
    bob_place = client.post("/places", headers=bob, json=VET).json()

    # Alice's pet with Bob's place, and Bob's pet with Alice's place: both 404.
    assert (
        client.post(
            "/trips", headers=headers, json=request(ready, place_id=bob_place["id"])
        ).status_code
        == 404
    )
    assert (
        client.post(
            "/trips", headers=headers, json=request(ready, pet_id=bob_pet["id"])
        ).status_code
        == 404
    )
    assert (
        client.post(
            "/trips/estimate", headers=headers, json={"place_id": bob_place["id"]}
        ).status_code
        == 404
    )

    trip = client.post("/trips", headers=headers, json=request(ready)).json()
    assert client.post(f"/trips/{trip['id']}/cancel", headers=bob).status_code == 404
    assert client.get("/trips", headers=bob).json() == []


def test_openstreetmap_falls_back_when_offline(monkeypatch):
    def offline(*args, **kwargs):
        raise geo.httpx.ConnectError("no network")

    monkeypatch.setattr(geo.httpx, "get", offline)
    osm = geo.OpenStreetMap()
    assert osm.geocode("123 Main St, Mason, OH") is None
    route = osm.route([geo.Point(39.36, -84.31), geo.Point(39.33, -84.39)])
    assert route.approximate is True
    assert 4 < route.miles < 7  # About 4.7 straight-line miles x 1.3.


class FakeResponse:
    def __init__(self, results):
        self.results = results

    def raise_for_status(self):
        pass

    def json(self):
        return self.results


def test_openstreetmap_searches_near_the_base(monkeypatch):
    calls = []

    def search(url, params, **kwargs):
        calls.append(params)
        return FakeResponse([{"lat": "30.75", "lon": "-99.23"}])  # Mason, Texas.

    monkeypatch.setattr(geo.httpx, "get", search)
    base = geo.Point(39.36, -84.31)
    assert geo.OpenStreetMap().geocode("Mason", near=base, within_miles=50) is None
    assert calls[0]["bounded"] == 1
    west, north, east, south = map(float, calls[0]["viewbox"].split(","))
    assert west < base.lng < east and south < base.lat < north
    assert geo.OpenStreetMap().geocode("Mason") == geo.Point(30.75, -99.23)
