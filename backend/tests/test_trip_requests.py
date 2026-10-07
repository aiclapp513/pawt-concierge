"""Requesting a trip: the price estimate, the request itself, and cancelling."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app import geo
from app.models import TripEvent, TripStatus
from tests.tokens import auth_header, make_token

HOME = {"line1": "123 Main St", "city": "Mason", "state": "OH", "zip": "45040"}
VET = {"kind": "vet", "name": "Mason Animal Hospital", "address": "100 Reading Rd, Mason, OH"}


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
    assert maps.lookups == 2  # Home and the vet, when they were saved.


def test_addresses_saved_while_the_map_was_down_are_checked_later(client, headers, ready, maps):
    maps.offline = True
    client.put("/me/address", headers=headers, json=HOME)
    maps.offline = False
    est = client.post(
        "/trips/estimate", headers=headers, json={"place_id": ready["place_id"]}
    ).json()
    assert est["route_miles"] == 12.4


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


def test_home_outside_service_area_is_flagged(client, headers, ready, maps):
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
