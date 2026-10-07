"""The client's trips: request one, see a price estimate first, list them, and cancel.

A trip runs PAWT's base -> client's home -> the vet, groomer or boarding place -> home.
Distance is measured along that whole route and charged per mile unless the client's
plan includes the trip. Waiting and the provider's own bill are charged at actual cost
later, so the estimate only says how they'll be charged.
"""

import uuid
from datetime import UTC, date, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import pricing
from app.accounts import DB, Me, home_address, own_pet
from app.auth import CurrentUser
from app.billing import current_subscription, roll_period, trips_in_period
from app.geo import OpenStreetMap, Point, get_maps, straight_line_miles
from app.models import (
    Address,
    BookingMode,
    Location,
    Pet,
    Plan,
    Provider,
    ProviderKind,
    Trip,
    TripEvent,
    TripStatus,
    WaitMode,
)
from app.places import own_place

router = APIRouter(tags=["trips"])

Maps = Annotated[OpenStreetMap, Depends(get_maps)]
Stage = Literal["in_progress", "upcoming", "past"]

IN_PROGRESS = {TripStatus.PICKED_UP, TripStatus.AT_APPOINTMENT, TripStatus.RETURNING}
PAST = {TripStatus.DELIVERED, TripStatus.CANCELLED}
# Before pickup, a client can still cancel on their own.
CANCELLABLE = {TripStatus.REQUESTED, TripStatus.APPOINTMENT_CONFIRMED, TripStatus.SCHEDULED}
# How far past the service area a client's vet or groomer can be, as a multiple of its radius.
PLACE_REACH = 2


def stage_of(trip_status: TripStatus) -> Stage:
    if trip_status in IN_PROGRESS:
        return "in_progress"
    if trip_status in PAST:
        return "past"
    return "upcoming"


# --- Estimates ------------------------------------------------------------


class EstimateIn(BaseModel):
    place_id: uuid.UUID
    wait_mode: WaitMode = WaitMode.WAIT


class EstimateOut(BaseModel):
    plan_code: str
    plan_name: str
    # Driving miles base -> home -> place -> home; None if an address couldn't be found.
    route_miles: float | None
    approximate: bool
    per_mile_cents: int
    trip_included: bool
    # None when the distance is unknown; PAWT confirms the price instead.
    trip_cents: int | None
    included_trips_per_month: int | None
    trips_used_this_period: int
    waiting_included: bool
    wait_first_block_minutes: int
    wait_first_block_cents: int
    wait_extra_block_minutes: int
    wait_extra_block_cents: int
    outside_service_area: bool


def full_address(a: Address) -> str:
    return f"{a.line1}, {a.city}, {a.state} {a.zip}"


def point_of(
    obj: Address | Provider,
    text: str,
    maps: OpenStreetMap,
    near: Point | None = None,
    within_miles: float = 0,
) -> Point | None:
    """The saved map point, looking it up the first time.

    With `near`, a point farther than `within_miles` is a wrong match (a bare "Mason" once
    found a Mason in another state), so it's dropped and looked up again nearby.
    """
    if obj.lat is not None and obj.lng is not None:
        saved = Point(obj.lat, obj.lng)
        if near is None or straight_line_miles(near, saved) <= within_miles:
            return saved
        obj.lat = obj.lng = None
    found = maps.geocode(text, near=near, within_miles=within_miles)
    if found is None:
        return None
    obj.lat, obj.lng = found.lat, found.lng
    return found


def plan_pricing(plan: Plan) -> pricing.PlanPricing:
    return pricing.PlanPricing(
        per_mile_cents=plan.per_mile_cents,
        included_trips_per_month=plan.included_trips_per_month,
        waiting_included=plan.waiting_included,
        wait_first_block_minutes=plan.wait_first_block_minutes,
        wait_first_block_cents=plan.wait_first_block_cents,
        wait_extra_block_minutes=plan.wait_extra_block_minutes,
        wait_extra_block_cents=plan.wait_extra_block_cents,
    )


def estimate(
    me: CurrentUser, session: Session, provider: Provider, maps: OpenStreetMap
) -> tuple[EstimateOut, Address]:
    sub = current_subscription(me, session)
    if sub is None:
        raise HTTPException(422, "Choose a plan on the Payment tab before requesting a trip")
    home = home_address(me, session)
    if home is None:
        raise HTTPException(422, "Add your home address in My details before requesting a trip")
    roll_period(sub, datetime.now(UTC))
    plan = session.get(Plan, sub.plan_id)
    location = session.get(Location, me.location_id)

    base = Point(location.base_lat, location.base_lng)
    home_point = point_of(home, full_address(home), maps)
    # Vets, groomers and boarding places are searched for near PAWT's base only.
    reach = location.service_radius_miles * PLACE_REACH
    place_point = point_of(provider, provider.address, maps, near=base, within_miles=reach)
    outside = False
    if home_point is not None:
        outside = straight_line_miles(base, home_point) > location.service_radius_miles
        home.in_service_area = not outside

    route = None
    if home_point is not None and place_point is not None:
        route = maps.route([base, home_point, place_point, home_point])

    rules = plan_pricing(plan)
    used = trips_in_period(sub, me, session)
    included = pricing.is_trip_included(rules, used)
    trip_cents = None
    if included:
        trip_cents = 0
    elif route is not None:
        trip_cents = pricing.mileage_cents(rules, route.miles)

    out = EstimateOut(
        plan_code=plan.code,
        plan_name=plan.name,
        route_miles=route.miles if route else None,
        approximate=route.approximate if route else False,
        per_mile_cents=plan.per_mile_cents,
        trip_included=included,
        trip_cents=trip_cents,
        included_trips_per_month=plan.included_trips_per_month,
        trips_used_this_period=used,
        waiting_included=plan.waiting_included,
        wait_first_block_minutes=plan.wait_first_block_minutes,
        wait_first_block_cents=plan.wait_first_block_cents,
        wait_extra_block_minutes=plan.wait_extra_block_minutes,
        wait_extra_block_cents=plan.wait_extra_block_cents,
        outside_service_area=outside,
    )
    return out, home


@router.post("/trips/estimate", response_model=EstimateOut)
def estimate_trip(body: EstimateIn, me: Me, session: DB, maps: Maps) -> EstimateOut:
    link = own_place(body.place_id, me, session)
    out, _ = estimate(me, session, link.provider, maps)
    session.commit()  # Keep the map points we looked up.
    return out


# --- Requests -------------------------------------------------------------


class TimeWindow(BaseModel):
    date: date
    time_of_day: Literal["morning", "afternoon", "evening"]


class TripRequest(BaseModel):
    pet_id: uuid.UUID
    place_id: uuid.UUID
    service_type: str = Field(min_length=1, max_length=80)
    booking_mode: BookingMode
    # When the client already booked the appointment.
    appointment_at: datetime | None = None
    # When PAWT books it: the client's preferred days and times, best first.
    preferred_windows: list[TimeWindow] = Field(default_factory=list, max_length=3)
    wait_mode: WaitMode
    notes: str | None = Field(default=None, max_length=1000)

    @field_validator("service_type")
    @classmethod
    def not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Say what the visit is for")
        return v.strip()

    @model_validator(mode="after")
    def booking_details(self) -> "TripRequest":
        now = datetime.now(UTC)
        if self.booking_mode == BookingMode.CLIENT_BOOKED:
            if self.appointment_at is None:
                raise ValueError("Enter the appointment date and time")
            when = self.appointment_at
            if when.tzinfo is None:
                when = when.replace(tzinfo=UTC)
            if when <= now:
                raise ValueError("The appointment must be in the future")
            self.preferred_windows = []
        else:
            if not self.preferred_windows:
                raise ValueError("Pick at least one day and time that works for you")
            if any(w.date < now.date() for w in self.preferred_windows):
                raise ValueError("Preferred days can't be in the past")
            self.appointment_at = None
        return self


class TripOut(BaseModel):
    id: uuid.UUID
    pet_id: uuid.UUID
    pet_name: str
    provider_name: str
    provider_kind: ProviderKind
    provider_address: str
    service_type: str
    booking_mode: BookingMode
    wait_mode: WaitMode
    status: TripStatus
    stage: Stage
    appointment_at: datetime | None
    preferred_windows: list[TimeWindow]
    route_miles: float | None
    notes: str | None
    requested_at: datetime
    can_cancel: bool


def trip_out(trip: Trip, pet_name: str, provider: Provider) -> TripOut:
    return TripOut(
        id=trip.id,
        pet_id=trip.pet_id,
        pet_name=pet_name,
        provider_name=provider.name,
        provider_kind=provider.kind,
        provider_address=provider.address,
        service_type=trip.service_type,
        booking_mode=trip.booking_mode,
        wait_mode=trip.wait_mode,
        status=trip.status,
        stage=stage_of(trip.status),
        appointment_at=trip.appointment_at,
        preferred_windows=trip.preferred_windows or [],
        route_miles=trip.route_miles,
        notes=trip.notes,
        requested_at=trip.created_at,
        can_cancel=trip.status in CANCELLABLE,
    )


@router.get("/trips", response_model=list[TripOut])
def list_trips(me: Me, session: DB) -> list[TripOut]:
    rows = session.execute(
        select(Trip, Pet.name, Provider)
        .join(Pet, Trip.pet_id == Pet.id)
        .join(Provider, Trip.provider_id == Provider.id)
        .where(Trip.client_user_id == me.user.id, Trip.location_id == me.location_id)
        .order_by(Trip.appointment_at.desc(), Trip.created_at.desc())
    )
    return [trip_out(trip, pet_name, provider) for trip, pet_name, provider in rows]


@router.post("/trips", response_model=TripOut, status_code=status.HTTP_201_CREATED)
def request_trip(body: TripRequest, me: Me, session: DB, maps: Maps) -> TripOut:
    pet = own_pet(body.pet_id, me, session)
    link = own_place(body.place_id, me, session)
    provider = link.provider
    quote, home = estimate(me, session, provider, maps)
    trip = Trip(
        location_id=me.location_id,
        client_user_id=me.user.id,
        pet_id=pet.id,
        provider_id=provider.id,
        service_type=body.service_type,
        booking_mode=body.booking_mode,
        wait_mode=body.wait_mode,
        appointment_at=body.appointment_at,
        preferred_windows=[w.model_dump(mode="json") for w in body.preferred_windows] or None,
        pickup_address_id=home.id,
        dropoff_address_id=home.id,
        status=TripStatus.REQUESTED,
        route_miles=quote.route_miles,
        notes=(body.notes or "").strip() or None,
    )
    session.add(trip)
    session.flush()
    session.add(
        TripEvent(
            location_id=me.location_id,
            trip_id=trip.id,
            status=TripStatus.REQUESTED,
            actor_user_id=me.user.id,
        )
    )
    session.commit()
    return trip_out(trip, pet.name, provider)


@router.post("/trips/{trip_id}/cancel", response_model=TripOut)
def cancel_trip(trip_id: uuid.UUID, me: Me, session: DB) -> TripOut:
    trip = session.scalar(
        select(Trip).where(
            Trip.id == trip_id,
            Trip.client_user_id == me.user.id,
            Trip.location_id == me.location_id,
        )
    )
    if trip is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Trip not found")
    if trip.status not in CANCELLABLE:
        raise HTTPException(409, "This trip can't be cancelled now. Call or text PAWT instead")
    trip.status = TripStatus.CANCELLED
    session.add(
        TripEvent(
            location_id=me.location_id,
            trip_id=trip.id,
            status=TripStatus.CANCELLED,
            actor_user_id=me.user.id,
            note="Cancelled by the client",
        )
    )
    session.commit()
    pet = session.get(Pet, trip.pet_id)
    return trip_out(trip, pet.name, session.get(Provider, trip.provider_id))
