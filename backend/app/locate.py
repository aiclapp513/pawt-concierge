"""Checking client addresses and places on the map when they're saved.

Each check records what the map found, so the client can see it's the right place, and
keeps the map point for pricing trips. If the map can't be reached, the address is saved
unchecked and looked up again the next time it's needed.
"""

from app.geo import MapsUnavailable, OpenStreetMap, Point, straight_line_miles
from app.models import Address, Location, Provider

FOUND = "found"
# The street was found but not the house number, which is common for newer homes.
STREET = "street"
NOT_FOUND = "not_found"
# How far past the service area a client's vet or groomer can be, as a multiple of its radius.
PLACE_REACH = 2


def base_of(location: Location) -> Point:
    return Point(location.base_lat, location.base_lng)


def full_address(a: Address) -> str:
    return f"{a.line1}, {a.city}, {a.state} {a.zip}"


def check(
    obj: Address | Provider,
    text: str,
    maps: OpenStreetMap,
    near: Point | None = None,
    within_miles: float = 0,
) -> None:
    """Looks the address up and records the result on it."""
    try:
        match = maps.lookup(text, near=near, within_miles=within_miles)
    except MapsUnavailable:
        obj.lat = obj.lng = obj.map_status = obj.found_address = None
        return
    if match is None:
        obj.lat = obj.lng = obj.found_address = None
        obj.map_status = NOT_FOUND
    else:
        obj.lat, obj.lng = match.point.lat, match.point.lng
        obj.found_address = match.label
        obj.map_status = FOUND if match.exact else STREET


def check_home(address: Address, location: Location, maps: OpenStreetMap) -> None:
    # Searched anywhere, so a home outside the area is found and flagged, not missed.
    check(address, full_address(address), maps)
    if address.lat is None:
        address.in_service_area = None
    else:
        miles = straight_line_miles(base_of(location), Point(address.lat, address.lng))
        address.in_service_area = miles <= location.service_radius_miles


def check_place(provider: Provider, location: Location, maps: OpenStreetMap) -> None:
    # Searched near PAWT's base only: a bare "Mason" once matched a Mason in another state.
    reach = location.service_radius_miles * PLACE_REACH
    check(provider, provider.address, maps, near=base_of(location), within_miles=reach)


def home_point(address: Address, location: Location, maps: OpenStreetMap) -> Point | None:
    """The home's map point, checking it first if that hasn't happened yet."""
    if address.lat is None and address.map_status != NOT_FOUND:
        check_home(address, location, maps)
    return Point(address.lat, address.lng) if address.lat is not None else None


def place_point(provider: Provider, location: Location, maps: OpenStreetMap) -> Point | None:
    """The place's map point, checking it first if needed.

    A point saved before places were limited to nearby can be far off; it's checked again.
    """
    if provider.lat is not None:
        reach = location.service_radius_miles * PLACE_REACH
        if straight_line_miles(base_of(location), Point(provider.lat, provider.lng)) > reach:
            provider.lat = provider.lng = provider.map_status = None
    if provider.lat is None and provider.map_status != NOT_FOUND:
        check_place(provider, location, maps)
    return Point(provider.lat, provider.lng) if provider.lat is not None else None
