"""Turning addresses into map points and measuring driving distance, for free.

Uses OpenStreetMap: Nominatim to find addresses and the public OSRM server for driving
routes. Both are free with fair-use limits (about one lookup a second), which suits the
demo. Points are saved on the address or place, so each is looked up once.

When a service can't be reached, distance falls back to a straight line times a typical
road factor, and the estimate says it's approximate.
"""

import math
from dataclasses import dataclass

import httpx

USER_AGENT = "PAWT-Concierge/0.1 (pet transport demo)"
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
OSRM_URL = "https://router.project-osrm.org/route/v1/driving/"
TIMEOUT = 8.0
METERS_PER_MILE = 1609.344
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

    def geocode(self, address: str) -> Point | None:
        try:
            resp = httpx.get(
                NOMINATIM_URL,
                params={"q": address, "format": "json", "limit": 1, "countrycodes": "us"},
                headers={"User-Agent": USER_AGENT},
                timeout=TIMEOUT,
            )
            resp.raise_for_status()
            results = resp.json()
        except (httpx.HTTPError, ValueError):
            return None
        if not results:
            return None
        return Point(lat=float(results[0]["lat"]), lng=float(results[0]["lon"]))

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
