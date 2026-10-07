"""Address suggestions while the client types, for home addresses and places."""

from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from app.accounts import DB, Me
from app.geo import Maps, MapsUnavailable, Suggestion, house_number
from app.locate import PLACE_REACH, base_of
from app.models import Location

router = APIRouter(tags=["addresses"])

MIN_CHARS = 3
# Recent answers, so typing back and forth doesn't ask the map service again.
CACHE_SIZE = 500
_cache: dict[tuple, list[Suggestion]] = {}


class SuggestionOut(BaseModel):
    # Set for Google suggestions: the street, city, state and ZIP come from
    # /addresses/details when the client picks one.
    place_id: str | None = None
    name: str | None
    line1: str
    city: str
    state: str
    zip: str
    address: str


@router.get("/addresses/suggest", response_model=list[SuggestionOut])
def suggest_addresses(
    me: Me,
    session: DB,
    maps: Maps,
    q: str = Query(max_length=200),
    kind: Literal["home", "place"] = "home",
    session_token: str | None = Query(default=None, max_length=64),
) -> list[SuggestionOut]:
    text = " ".join(q.split())
    if len(text) < MIN_CHARS:
        return []
    location = session.get(Location, me.location_id)
    key = (me.location_id, kind, text.lower())
    if key not in _cache:
        # Homes: nearest first, but anywhere. Places: near PAWT only, as when they're saved.
        within = location.service_radius_miles * PLACE_REACH if kind == "place" else None
        try:
            found = maps.suggest(
                text, near=base_of(location), within_miles=within, session=session_token
            )
        except MapsUnavailable:
            return []  # Typing still works; the address is checked when saved.
        if len(_cache) >= CACHE_SIZE:
            _cache.pop(next(iter(_cache)))
        _cache[key] = found
    return [out_of(s, house_number(text)) for s in _cache[key]]


@router.get("/addresses/details", response_model=SuggestionOut)
def address_details(
    me: Me,
    maps: Maps,
    place_id: str = Query(max_length=300),
    session_token: str | None = Query(default=None, max_length=64),
) -> SuggestionOut:
    """The street, city, state and ZIP of a Google suggestion the client picked."""
    try:
        found = maps.details(place_id, session=session_token)
    except MapsUnavailable:
        found = None
    if found is None:
        raise HTTPException(404, "Couldn't get that address. Type it in instead.")
    return out_of(found, None)


def out_of(s: Suggestion, typed_number: str | None) -> SuggestionOut:
    line1 = s.line1
    # The map often has the street but not a newer home's number: keep the one typed.
    if typed_number and line1 and not line1[:1].isdigit():
        line1 = f"{typed_number} {line1}"
    address = s.label or f"{line1}, {s.city}, {s.state} {s.zip}".strip()
    return SuggestionOut(
        place_id=s.place_id,
        name=s.name,
        line1=line1,
        city=s.city,
        state=s.state,
        zip=s.zip,
        address=address,
    )
