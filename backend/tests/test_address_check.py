"""Checking home addresses and places on the map when they're saved."""

import pytest

from app import geo
from tests.tokens import auth_header, make_token

HOME = {"line1": "123 Main St", "city": "Mason", "state": "OH", "zip": "45040"}
VET = {"kind": "vet", "name": "Mason Animal Hospital", "address": "100 Reading Rd, Mason, OH"}


@pytest.fixture
def headers():
    return auth_header(make_token())


def test_home_address_found_on_the_map(client, headers):
    address = client.put("/me/address", headers=headers, json=HOME).json()["address"]
    assert address["map_status"] == "found"
    assert address["found_address"] == "123 Main St, Mason, OH 45040 (on the map)"
    assert address["in_service_area"] is True
    assert client.get("/me", headers=headers).json()["address"]["map_status"] == "found"


def test_home_whose_house_number_isnt_on_the_map(client, headers, maps, plans):
    maps.street_only.add("123 Main St, Mason, OH 45040")
    address = client.put("/me/address", headers=headers, json=HOME).json()["address"]
    assert address["map_status"] == "street"  # Street found; trips still get priced.
    client.put("/me/subscription", headers=headers, json={"plan_code": "A"})
    place = client.post("/places", headers=headers, json=VET).json()
    est = client.post("/trips/estimate", headers=headers, json={"place_id": place["id"]})
    assert est.json()["route_miles"] == 12.4


def test_home_address_not_on_the_map(client, headers):
    body = {**HOME, "line1": "999 Nowhere Ln"}
    address = client.put("/me/address", headers=headers, json=body).json()["address"]
    assert address["map_status"] == "not_found"
    assert address["found_address"] is None


def test_home_outside_the_area_is_found_and_flagged(client, headers):
    body = {"line1": "9 Far Away Rd", "city": "Columbus", "state": "OH", "zip": "43215"}
    address = client.put("/me/address", headers=headers, json=body).json()["address"]
    assert address["map_status"] == "found"
    assert address["in_service_area"] is False


def test_address_saves_when_the_map_is_down(client, headers, maps):
    maps.offline = True
    resp = client.put("/me/address", headers=headers, json=HOME)
    assert resp.status_code == 200
    assert resp.json()["address"]["map_status"] is None  # Unchecked, not "not found".


def test_place_found_near_pawt(client, headers):
    place = client.post("/places", headers=headers, json=VET).json()
    assert place["map_status"] == "found"
    assert place["found_address"] == "100 Reading Rd, Mason, OH (on the map)"
    assert client.get("/places", headers=headers).json()[0]["map_status"] == "found"


def test_place_far_from_pawt_is_not_found(client, headers, maps):
    # "Mason" alone once matched a Mason in another state, about 1,200 miles away.
    maps.points["Mason"] = geo.Point(30.75, -99.23)  # Mason, Texas.
    place = client.post("/places", headers=headers, json={**VET, "address": "Mason"}).json()
    assert place["map_status"] == "not_found"


def test_changing_a_place_address_checks_it_again(client, headers, maps):
    place = client.post("/places", headers=headers, json={**VET, "address": "Nowhere"}).json()
    assert place["map_status"] == "not_found"
    place = client.patch(
        f"/places/{place['id']}", headers=headers, json={"address": VET["address"]}
    ).json()
    assert place["map_status"] == "found"
    before = maps.lookups
    client.patch(f"/places/{place['id']}", headers=headers, json={"name": "Renamed"})
    assert maps.lookups == before  # Only an address change needs the map.


class FakeResponse:
    def __init__(self, results):
        self.results = results

    def raise_for_status(self):
        pass

    def json(self):
        return self.results


TEXAS = {
    "lat": "30.75",
    "lon": "-99.23",
    "display_name": "Mason, Mason County, Texas, United States",
    "address": {"town": "Mason", "county": "Mason County", "state": "Texas", "postcode": "76856"},
}


def test_openstreetmap_searches_near_the_base(monkeypatch):
    calls = []

    def search(url, params, **kwargs):
        calls.append(params)
        return FakeResponse([TEXAS])

    monkeypatch.setattr(geo.httpx, "get", search)
    base = geo.Point(39.36, -84.31)
    assert geo.OpenStreetMap().lookup("Mason", near=base, within_miles=50) is None
    assert calls[0]["bounded"] == 1
    west, north, east, south = map(float, calls[0]["viewbox"].split(","))
    assert west < base.lng < east and south < base.lat < north

    match = geo.OpenStreetMap().lookup("Mason")
    assert match.point == geo.Point(30.75, -99.23)
    assert match.label == "Mason, Texas 76856"


def test_found_address_reads_like_an_address():
    result = {
        "display_name": "100, Reading Road, Mason, Warren County, Ohio, 45040, United States",
        "address": {
            "house_number": "100",
            "road": "Reading Road",
            "city": "Mason",
            "county": "Warren County",
            "state": "Ohio",
            "postcode": "45040",
        },
    }
    assert geo.label_of(result) == "100 Reading Road, Mason, Ohio 45040"
    assert geo.label_of({"display_name": "Somewhere"}) == "Somewhere"


def test_openstreetmap_offline(monkeypatch):
    def offline(*args, **kwargs):
        raise geo.httpx.ConnectError("no network")

    monkeypatch.setattr(geo.httpx, "get", offline)
    osm = geo.OpenStreetMap()
    with pytest.raises(geo.MapsUnavailable):
        osm.lookup("123 Main St, Mason, OH")
    route = osm.route([geo.Point(39.36, -84.31), geo.Point(39.33, -84.39)])
    assert route.approximate is True
    assert 4 < route.miles < 7  # About 4.7 straight-line miles x 1.3.
