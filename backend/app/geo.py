"""Turning addresses into map points and measuring driving distance, for free.

Uses OpenStreetMap: Nominatim to find addresses and the public OSRM server for driving
routes. Both are free with fair-use limits (about one lookup a second), which suits the
demo. Points are saved on the address or place, so each is looked up once.

When a service can't be reached, distance falls back to a straight line times a typical
road factor, and the estimate says it's approximate.
"""

import math
from dataclasses import dataclass
from typing import Annotated

import httpx
from fastapi import Depends

USER_AGENT = "PAWT-Concierge/0.1 (pet transport demo)"
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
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

        With `near`, only matches within that many miles count, so a bare "Mason" finds
        Mason, Ohio and not a Mason in another state. Raises MapsUnavailable when the map
        service can't be reached, which is different from the address not existing.
        """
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
        if not results:
            return None
        found = Point(lat=float(results[0]["lat"]), lng=float(results[0]["lon"]))
        if near is not None and straight_line_miles(near, found) > within_miles:
            return None  # The box's corners reach a little past the circle.
        return Match(point=found, label=label_of(results[0]))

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
