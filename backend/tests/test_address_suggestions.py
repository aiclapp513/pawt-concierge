"""Address suggestions while the client types."""

import pytest

from app import geo, suggest
from tests.tokens import auth_header, make_token


@pytest.fixture(autouse=True)
def fresh_cache():
    suggest._cache.clear()


@pytest.fixture
def headers():
    return auth_header(make_token())


def ask(client, headers, q, kind="home"):
    resp = client.get("/addresses/suggest", headers=headers, params={"q": q, "kind": kind})
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_home_suggestions_fill_the_address_fields(client, headers):
    [hit] = ask(client, headers, "6200 snider")
    assert hit == {
        "place_id": None,
        "name": None,
        "line1": "6200 Snider Rd",
        "city": "Mason",
        "state": "OH",
        "zip": "45040",
        "address": "6200 Snider Rd, Mason, OH 45040",
    }


def test_typed_house_number_is_kept_when_the_map_only_knows_the_street(client, headers):
    [hit] = ask(client, headers, "5806 Reflections")
    assert hit["line1"] == "5806 Reflections Way"
    assert hit["address"] == "5806 Reflections Way, Mason, OH 45040"
    [hit] = ask(client, headers, "6200 Snider")
    assert hit["line1"] == "6200 Snider Rd"  # The map's own number isn't doubled.


def test_place_suggestions_find_businesses_nearby_only(client, headers):
    hits = ask(client, headers, "Mason", kind="place")
    assert "Mason Animal Hospital" in [h["name"] for h in hits]
    assert all(h["state"] == "OH" for h in hits)  # Not Mason, Texas.
    assert any(h["state"] == "TX" for h in ask(client, headers, "Mason"))  # Homes: anywhere.


def test_short_text_gets_no_suggestions(client, headers, maps):
    assert ask(client, headers, "ma") == []
    assert maps.lookups == 0


def test_repeat_searches_are_remembered(client, headers, maps):
    ask(client, headers, "6200 Snider")
    ask(client, headers, "6200  snider ")
    assert maps.lookups == 1


def test_no_suggestions_when_the_map_is_down(client, headers, maps):
    maps.offline = True
    assert ask(client, headers, "6200 Snider") == []


def test_suggestions_need_sign_in(client):
    assert client.get("/addresses/suggest", params={"q": "6200 Snider"}).status_code == 401


class FakeResponse:
    def __init__(self, body):
        self.body = body

    def raise_for_status(self):
        pass

    def json(self):
        return self.body


def feature(lng, lat, **props):
    return {"geometry": {"coordinates": [lng, lat]}, "properties": {"countrycode": "US", **props}}


VET = feature(
    -84.315,
    39.335,
    osm_key="amenity",
    osm_value="veterinary",
    name="Mason Animal Hospital",
    housenumber="100",
    street="Reading Road",
    city="Mason",
    state="Ohio",
    postcode="45040",
)
HOUSE = feature(
    -84.268,
    39.375,
    osm_key="place",
    osm_value="house",
    housenumber="6200",
    street="Snider Road",
    city="Mason",
    state="Ohio",
    postcode="45040",
)
TEXAS = feature(-99.23, 30.75, osm_key="place", osm_value="town", name="Mason", state="Texas")


def test_photon_results_become_suggestions(monkeypatch):
    calls = []

    def search(url, params, **kwargs):
        calls.append(params)
        return FakeResponse({"features": [VET, HOUSE, TEXAS, VET]})

    monkeypatch.setattr(geo.httpx, "get", search)
    base = geo.Point(39.36, -84.31)
    found = geo.OpenStreetMap().suggest("mason", near=base, within_miles=50)
    assert [(s.name, s.address) for s in found] == [
        ("Mason Animal Hospital", "100 Reading Road, Mason, OH 45040"),
        (None, "6200 Snider Road, Mason, OH 45040"),
    ]  # The town of Mason, Texas has no street, and the repeat is dropped.
    west, south, east, north = map(float, calls[0]["bbox"].split(","))
    assert west < base.lng < east and south < base.lat < north
    assert calls[0]["lat"] == "39.3600"


def test_photon_offline(monkeypatch):
    def offline(*args, **kwargs):
        raise geo.httpx.ConnectError("no network")

    monkeypatch.setattr(geo.httpx, "get", offline)
    with pytest.raises(geo.MapsUnavailable):
        geo.OpenStreetMap().suggest("mason", near=geo.Point(39.36, -84.31))


def nominatim_then_photon(monkeypatch, nominatim, photon):
    def search(url, params, **kwargs):
        if url == geo.NOMINATIM_URL:
            return FakeResponse(nominatim)
        return FakeResponse({"features": photon})

    monkeypatch.setattr(geo.httpx, "get", search)


STREET = feature(
    -84.33,
    39.35,
    osm_key="highway",
    osm_value="residential",
    name="Reflections Way",
    city="Mason",
    state="Ohio",
    postcode="45040",
)


def test_lookup_finds_the_street_when_the_house_number_is_missing(monkeypatch):
    nominatim_then_photon(monkeypatch, [], [STREET])
    match = geo.OpenStreetMap().lookup("5806 Reflections Way, Mason, OH 45040")
    assert match.label == "Reflections Way, Mason, OH 45040"
    assert match.exact is False
    assert match.point == geo.Point(39.35, -84.33)


def test_lookup_ignores_a_different_street(monkeypatch):
    nominatim_then_photon(monkeypatch, [], [HOUSE])  # Snider Road, not what was typed.
    assert geo.OpenStreetMap().lookup("5806 Reflections Way, Mason, OH 45040") is None


def test_lookup_exact_when_the_house_number_is_found(monkeypatch):
    nominatim_then_photon(
        monkeypatch,
        [
            {
                "lat": "39.375",
                "lon": "-84.268",
                "address": {
                    "house_number": "6200",
                    "road": "Snider Road",
                    "city": "Mason",
                    "state": "Ohio",
                    "postcode": "45040",
                },
            }
        ],
        [],
    )
    match = geo.OpenStreetMap().lookup("6200 Snider Rd, Mason, OH 45040")
    assert match.exact is True
    assert match.label == "6200 Snider Road, Mason, Ohio 45040"


CENSUS_HIT = {
    "result": {
        "addressMatches": [
            {
                "matchedAddress": "5806 REFLECTIONS WAY, MASON, OH, 45040",
                "coordinates": {"x": -84.3301, "y": 39.3502},
            }
        ]
    }
}


def three_services(monkeypatch, census, nominatim, photon):
    calls = []

    def search(url, params, **kwargs):
        calls.append(url)
        if url == geo.CENSUS_URL:
            if census is None:
                raise geo.httpx.ConnectError("census down")
            return FakeResponse(census)
        if url == geo.NOMINATIM_URL:
            return FakeResponse(nominatim)
        return FakeResponse({"features": photon})

    monkeypatch.setattr(geo.httpx, "get", search)
    return calls


def test_census_finds_the_exact_house(monkeypatch):
    calls = three_services(monkeypatch, CENSUS_HIT, [], [STREET])
    match = geo.OpenStreetMap().lookup("5806 Reflections Way, Mason, OH 45040")
    assert match.exact is True
    assert match.label == "5806 Reflections Way, Mason, OH 45040"
    assert match.point == geo.Point(39.3502, -84.3301)
    assert calls == [geo.CENSUS_URL]  # No need to ask OpenStreetMap.


def test_census_is_only_asked_about_street_addresses(monkeypatch):
    calls = three_services(monkeypatch, CENSUS_HIT, [], [])
    assert geo.OpenStreetMap().lookup("Mason Animal Hospital") is None
    assert geo.CENSUS_URL not in calls


def test_falls_back_to_openstreetmap_when_census_is_down_or_far(monkeypatch):
    three_services(monkeypatch, None, [], [STREET])
    match = geo.OpenStreetMap().lookup("5806 Reflections Way, Mason, OH 45040")
    assert match.exact is False  # The street, from Photon.

    far = {"result": {"addressMatches": [{**CENSUS_HIT["result"]["addressMatches"][0]}]}}
    far["result"]["addressMatches"][0]["coordinates"] = {"x": -99.23, "y": 30.75}
    three_services(monkeypatch, far, [], [STREET])
    near = geo.Point(39.36, -84.31)
    match = geo.OpenStreetMap().lookup("5806 Reflections Way, Mason", near=near, within_miles=50)
    assert match.point == geo.Point(39.35, -84.33)  # The nearby street, not the far match.


GOOGLE_SUGGESTIONS = {
    "suggestions": [
        {
            "placePrediction": {
                "placeId": "home123",
                "text": {"text": "5806 Reflections Way, Mason, OH, USA"},
                "structuredFormat": {
                    "mainText": {"text": "5806 Reflections Way"},
                    "secondaryText": {"text": "Mason, OH, USA"},
                },
                "types": ["premise", "street_address", "geocode"],
            }
        },
        {
            "placePrediction": {
                "placeId": "vet456",
                "text": {"text": "Mason Animal Hospital, Reading Road, Mason, OH, USA"},
                "structuredFormat": {
                    "mainText": {"text": "Mason Animal Hospital"},
                    "secondaryText": {"text": "Reading Road, Mason, OH, USA"},
                },
                "types": ["veterinary_care", "establishment", "point_of_interest"],
            }
        },
    ]
}

GOOGLE_DETAILS = {
    "location": {"latitude": 39.3502, "longitude": -84.3301},
    "addressComponents": [
        {"longText": "5806", "shortText": "5806", "types": ["street_number"]},
        {"longText": "Reflections Way", "shortText": "Reflections Way", "types": ["route"]},
        {"longText": "Mason", "shortText": "Mason", "types": ["locality", "political"]},
        {
            "longText": "Ohio",
            "shortText": "OH",
            "types": ["administrative_area_level_1", "political"],
        },
        {"longText": "45040", "shortText": "45040", "types": ["postal_code"]},
    ],
}


@pytest.fixture
def google(monkeypatch):
    """Turns on Google Places and records what's sent to it."""
    monkeypatch.setattr(geo.settings, "google_maps_api_key", "test-key")
    sent = {}

    def post(url, json, headers, **kwargs):
        sent.update(url=url, body=json, headers=headers)
        return FakeResponse(GOOGLE_SUGGESTIONS)

    def get(url, params=None, headers=None, **kwargs):
        sent.update(details_url=url, details_params=params, details_headers=headers)
        return FakeResponse(GOOGLE_DETAILS)

    monkeypatch.setattr(geo.httpx, "post", post)
    monkeypatch.setattr(geo.httpx, "get", get)
    return sent


def test_google_suggestions(google):
    base = geo.Point(39.36, -84.31)
    found = geo.OpenStreetMap().suggest("5806 refl", near=base, session="s1")
    assert [(s.place_id, s.name, s.address) for s in found] == [
        ("home123", None, "5806 Reflections Way, Mason, OH"),
        ("vet456", "Mason Animal Hospital", "Reading Road, Mason, OH"),
    ]
    assert google["headers"]["X-Goog-Api-Key"] == "test-key"
    assert google["body"]["sessionToken"] == "s1"
    assert google["body"]["includedRegionCodes"] == ["us"]
    assert "locationBias" in google["body"]  # Homes: nearby first, but anywhere.

    geo.OpenStreetMap().suggest("mason vet", near=base, within_miles=50)
    box = google["body"]["locationRestriction"]["rectangle"]  # Places: nearby only.
    assert box["low"]["latitude"] < base.lat < box["high"]["latitude"]


def test_google_details_fill_the_address_fields(google):
    s = geo.OpenStreetMap().details("home123", session="s1")
    assert (s.line1, s.city, s.state, s.zip) == ("5806 Reflections Way", "Mason", "OH", "45040")
    assert google["details_url"].endswith("/places/home123")
    assert google["details_params"] == {"sessionToken": "s1"}
    # Only the cheapest (Essentials) fields are asked for.
    assert google["details_headers"]["X-Goog-FieldMask"] == "addressComponents,location"


def test_details_endpoint(client, headers, maps):
    maps.places_by_id["home123"] = geo.Suggestion(
        None, "5806 Reflections Way", "Mason", "OH", "45040", 39.35, -84.33
    )
    resp = client.get(
        "/addresses/details", headers=headers, params={"place_id": "home123", "session_token": "s1"}
    )
    assert resp.json()["address"] == "5806 Reflections Way, Mason, OH 45040"
    missing = client.get("/addresses/details", headers=headers, params={"place_id": "nope"})
    assert missing.status_code == 404


def test_without_a_google_key_details_are_not_available(monkeypatch):
    monkeypatch.setattr(geo.settings, "google_maps_api_key", "")
    assert geo.OpenStreetMap().details("home123") is None
