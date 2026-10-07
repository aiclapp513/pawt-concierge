"""Turning addresses into map points and measuring driving distance, for free.

Uses the US Census address finder for street addresses (it knows house-number ranges, so
it places newer homes), OpenStreetMap's Nominatim and Photon for everything else and for
suggestions while typing, and the public OSRM server for driving routes. All are free;
the OpenStreetMap ones ask for fair use (about one lookup a second), which suits the demo. Points are saved on the address or place, so each is looked up once.

When a service can't be reached, distance falls back to a straight line times a typical
road factor, and the estimate says it's approximate.
"""

import math
import re
from dataclasses import dataclass
from typing import Annotated

import httpx
from fastapi import Depends

USER_AGENT = "PAWT-Concierge/0.1 (pet transport demo)"
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
# Photon is built for search-as-you-type on OpenStreetMap data; Nominatim asks apps not to.
PHOTON_URL = "https://photon.komoot.io/api/"
# The US Census address finder knows each street's house-number ranges, so it places
# homes that OpenStreetMap doesn't have yet. Free, no key.
CENSUS_URL = "https://geocoding.geo.census.gov/geocoder/locations/onelineaddress"
OSRM_URL = "https://router.project-osrm.org/route/v1/driving/"
TIMEOUT = 8.0
METERS_PER_MILE = 1609.344
MILES_PER_DEGREE = 69.0  # Of latitude, near enough.
# Roads are rarely straight: a straight-line distance times this is a fair guess.
ROAD_FACTOR = 1.3


@dataclass(frozen=True)
class Point:
    lat: float
    lng: float


@dataclass(frozen=True)
class Route:
    miles: float
    # True when the driving route couldn't be fetched and the distance is a guess.
    approximate: bool


@dataclass(frozen=True)
class Match:
    point: Point
    # The address as the map knows it, e.g. "6200 Snider Road, Mason, Ohio 45040".
    label: str
    # False when only the street was found, not the house number typed.
    exact: bool = True


class MapsUnavailable(Exception):
    """The map service couldn't be reached, so an address couldn't be checked."""


def label_of(result: dict) -> str:
    """A short, familiar address from a Nominatim result."""
    a = result.get("address") or {}
    street = " ".join(p for p in (a.get("house_number"), a.get("road")) if p)
    town = next(
        (a[k] for k in ("city", "town", "village", "hamlet", "suburb", "county") if a.get(k)),
        None,
    )
    region = " ".join(p for p in (a.get("state"), a.get("postcode")) if p)
    parts = [p for p in (street, town, region) if p]
    return ", ".join(parts) if parts else result.get("display_name", "")


US_STATES = {
    "Alabama": "AL", "Alaska": "AK", "Arizona": "AZ", "Arkansas": "AR", "California": "CA",
    "Colorado": "CO", "Connecticut": "CT", "Delaware": "DE", "District of Columbia": "DC",
    "Florida": "FL", "Georgia": "GA", "Hawaii": "HI", "Idaho": "ID", "Illinois": "IL",
    "Indiana": "IN", "Iowa": "IA", "Kansas": "KS", "Kentucky": "KY", "Louisiana": "LA",
    "Maine": "ME", "Maryland": "MD", "Massachusetts": "MA", "Michigan": "MI",
    "Minnesota": "MN", "Mississippi": "MS", "Missouri": "MO", "Montana": "MT",
    "Nebraska": "NE", "Nevada": "NV", "New Hampshire": "NH", "New Jersey": "NJ",
    "New Mexico": "NM", "New York": "NY", "North Carolina": "NC", "North Dakota": "ND",
    "Ohio": "OH", "Oklahoma": "OK", "Oregon": "OR", "Pennsylvania": "PA",
    "Rhode Island": "RI", "South Carolina": "SC", "South Dakota": "SD", "Tennessee": "TN",
    "Texas": "TX", "Utah": "UT", "Vermont": "VT", "Virginia": "VA", "Washington": "WA",
    "West Virginia": "WV", "Wisconsin": "WI", "Wyoming": "WY",
}  # fmt: skip


@dataclass(frozen=True)
class Suggestion:
    """An address offered while the client types, split into the fields our forms use."""

    # A business or place name, like "Mason Animal Hospital", when the match is one.
    name: str | None
    line1: str
    city: str
    state: str  # Two letters, like "OH".
    zip: str
    lat: float
    lng: float

    @property
    def address(self) -> str:
        return f"{self.line1}, {self.city}, {self.state} {self.zip}".strip()


def suggestion_of(feature: dict) -> Suggestion | None:
    """A Photon result as a Suggestion, or None if it isn't a full US street address."""
    p = feature.get("properties") or {}
    if p.get("countrycode", "").upper() != "US":
        return None
    street = p.get("street") or (p.get("name") if p.get("osm_key") == "highway" else None)
    line1 = " ".join(x for x in (p.get("housenumber"), street) if x)
    city = p.get("city") or p.get("town") or p.get("village") or p.get("district")
    state = US_STATES.get(p.get("state", ""), "")
    if not (line1 and city and state):
        return None
    name = p.get("name")
    if name in (street, line1) or p.get("osm_key") in ("highway", "place"):
        name = None
    lng, lat = feature["geometry"]["coordinates"][:2]
    return Suggestion(
        name=name,
        line1=line1,
        city=city,
        state=state,
        zip=(p.get("postcode") or "").split(";")[0],
        lat=lat,
        lng=lng,
    )


def house_number(text: str) -> str | None:
    """The house number at the start of an address, like "5806" or "12B"."""
    m = re.match(r"\s*(\d+[A-Za-z]?)\b", text)
    return m.group(1) if m else None


def census_label(matched: str) -> str:
    """ "5806 REFLECTIONS WAY, MASON, OH, 45040" as "5806 Reflections Way, Mason, OH 45040"."""
    parts = [p.strip() for p in matched.split(",")]
    if len(parts) == 4:
        street, city, state, zip_code = parts
        return f"{street.title()}, {city.title()}, {state} {zip_code}"
    return matched.title()


def same_street(typed: str, line1: str) -> bool:
    """Whether a found street plausibly is the one typed: its first real word appears."""
    words = [w for w in re.findall(r"[a-z]+", line1.lower()) if len(w) > 2]
    return bool(words) and words[0] in typed.lower()


def straight_line_miles(a: Point, b: Point) -> float:
    """Distance over the earth's surface (haversine)."""
    radius_miles = 3958.8
    lat1, lat2 = math.radians(a.lat), math.radians(b.lat)
    d_lat = lat2 - lat1
    d_lng = math.radians(b.lng - a.lng)
    h = math.sin(d_lat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(d_lng / 2) ** 2
    return 2 * radius_miles * math.asin(math.sqrt(h))


class OpenStreetMap:
    """Looks up addresses and driving routes. Swapped for a fake in tests."""

    def lookup(
        self, address: str, near: Point | None = None, within_miles: float = 0
    ) -> Match | None:
        """Finds the address on the map, or None if it isn't there.

        Tries Nominatim first, then Photon, which is more forgiving about a ZIP code or
        town name that differs from OpenStreetMap's. With `near`, only matches within
        that many miles count, so a bare "Mason" finds Mason, Ohio and not a Mason in
        another state. Raises MapsUnavailable when the map service can't be reached,
        which is different from the address not existing.
        """
        if house_number(address):
            census = self.census(address)
            if census and (near is None or straight_line_miles(near, census.point) <= within_miles):
                return census
        params: dict = {
            "q": address,
            "format": "json",
            "limit": 1,
            "countrycodes": "us",
            "addressdetails": 1,
        }
        if near is not None:
            d_lat = within_miles / MILES_PER_DEGREE
            d_lng = d_lat / math.cos(math.radians(near.lat))
            box = (near.lng - d_lng, near.lat + d_lat, near.lng + d_lng, near.lat - d_lat)
            params.update(viewbox=",".join(f"{v:.4f}" for v in box), bounded=1)
        try:
            resp = httpx.get(
                NOMINATIM_URL,
                params=params,
                headers={"User-Agent": USER_AGENT},
                timeout=TIMEOUT,
            )
            resp.raise_for_status()
            results = resp.json()
        except (httpx.HTTPError, ValueError) as err:
            raise MapsUnavailable from err
        if results:
            found = Point(lat=float(results[0]["lat"]), lng=float(results[0]["lon"]))
            has_number = bool((results[0].get("address") or {}).get("house_number"))
            label = label_of(results[0])
        else:
            hit = next(
                (
                    s
                    for s in self.suggest(address, near, within_miles if near else None)
                    if same_street(address, s.line1)
                ),
                None,
            )
            if hit is None:
                return None
            found = Point(hit.lat, hit.lng)
            has_number = hit.line1[:1].isdigit()
            label = hit.address
        if near is not None and straight_line_miles(near, found) > within_miles:
            return None  # The box's corners reach a little past the circle.
        # A new house is often missing from the map while its street is there.
        exact = has_number or house_number(address) is None
        return Match(point=found, label=label, exact=exact)

    def census(self, address: str) -> Match | None:
        """The address from the US Census finder, or None if it isn't found or can't be
        reached (OpenStreetMap is tried next either way)."""
        try:
            resp = httpx.get(
                CENSUS_URL,
                params={"address": address, "benchmark": "Public_AR_Current", "format": "json"},
                headers={"User-Agent": USER_AGENT},
                timeout=TIMEOUT,
            )
            resp.raise_for_status()
            matches = resp.json()["result"]["addressMatches"]
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            return None
        if not matches:
            return None
        best = matches[0]
        point = Point(lat=float(best["coordinates"]["y"]), lng=float(best["coordinates"]["x"]))
        return Match(point=point, label=census_label(best["matchedAddress"]), exact=True)

    def suggest(
        self, text: str, near: Point | None, within_miles: float | None = None, limit: int = 5
    ) -> list[Suggestion]:
        """Addresses and businesses that match what the client has typed so far.

        Results nearest `near` come first; with `within_miles`, farther ones are left out.
        Raises MapsUnavailable when the service can't be reached.
        """
        params: dict = {"q": text, "limit": limit * 2, "lang": "en"}
        if near is not None:
            params.update(lat=f"{near.lat:.4f}", lon=f"{near.lng:.4f}")
        if near is not None and within_miles is not None:
            d_lat = within_miles / MILES_PER_DEGREE
            d_lng = d_lat / math.cos(math.radians(near.lat))
            box = (near.lng - d_lng, near.lat - d_lat, near.lng + d_lng, near.lat + d_lat)
            params["bbox"] = ",".join(f"{v:.4f}" for v in box)
        try:
            resp = httpx.get(
                PHOTON_URL, params=params, headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT
            )
            resp.raise_for_status()
            features = resp.json().get("features", [])
        except (httpx.HTTPError, ValueError, AttributeError) as err:
            raise MapsUnavailable from err
        found: list[Suggestion] = []
        for feature in features:
            s = suggestion_of(feature)
            if s is None or s in found:
                continue
            if (
                near is not None
                and within_miles is not None
                and (straight_line_miles(near, Point(s.lat, s.lng)) > within_miles)
            ):
                continue
            found.append(s)
        return found[:limit]

    def route(self, stops: list[Point]) -> Route:
        """Driving distance through the stops in order."""
        coords = ";".join(f"{p.lng},{p.lat}" for p in stops)
        try:
            resp = httpx.get(
                OSRM_URL + coords,
                params={"overview": "false"},
                headers={"User-Agent": USER_AGENT},
                timeout=TIMEOUT,
            )
            resp.raise_for_status()
            meters = resp.json()["routes"][0]["distance"]
            return Route(miles=round(meters / METERS_PER_MILE, 1), approximate=False)
        except (httpx.HTTPError, ValueError, KeyError, IndexError):
            legs = zip(stops, stops[1:], strict=False)
            miles = sum(straight_line_miles(a, b) for a, b in legs) * ROAD_FACTOR
            return Route(miles=round(miles, 1), approximate=True)


maps = OpenStreetMap()


def get_maps() -> OpenStreetMap:
    return maps


Maps = Annotated[OpenStreetMap, Depends(get_maps)]
