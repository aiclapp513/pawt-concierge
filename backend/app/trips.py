"""The client's Trips tab: their trips, grouped as in progress, upcoming and past.

Requesting a trip comes next; this lists whatever trips exist for the client.
"""

import uuid
from datetime import datetime
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import select

from app.accounts import DB, Me
from app.models import BookingMode, Pet, Provider, ProviderKind, Trip, TripStatus, WaitMode

router = APIRouter(tags=["trips"])

Stage = Literal["in_progress", "upcoming", "past"]

IN_PROGRESS = {TripStatus.PICKED_UP, TripStatus.AT_APPOINTMENT, TripStatus.RETURNING}
PAST = {TripStatus.DELIVERED, TripStatus.CANCELLED}


def stage_of(trip_status: TripStatus) -> Stage:
    if trip_status in IN_PROGRESS:
        return "in_progress"
    if trip_status in PAST:
        return "past"
    return "upcoming"


class TripOut(BaseModel):
    id: uuid.UUID
    pet_id: uuid.UUID
    pet_name: str
    provider_name: str
    provider_kind: ProviderKind
    service_type: str
    booking_mode: BookingMode
    wait_mode: WaitMode
    status: TripStatus
    stage: Stage
    appointment_at: datetime | None
    requested_at: datetime


@router.get("/trips", response_model=list[TripOut])
def list_trips(me: Me, session: DB) -> list[TripOut]:
    rows = session.execute(
        select(Trip, Pet.name, Provider)
        .join(Pet, Trip.pet_id == Pet.id)
        .join(Provider, Trip.provider_id == Provider.id)
        .where(Trip.client_user_id == me.user.id, Trip.location_id == me.location_id)
        .order_by(Trip.appointment_at.desc(), Trip.created_at.desc())
    )
    return [
        TripOut(
            id=trip.id,
            pet_id=trip.pet_id,
            pet_name=pet_name,
            provider_name=provider.name,
            provider_kind=provider.kind,
            service_type=trip.service_type,
            booking_mode=trip.booking_mode,
            wait_mode=trip.wait_mode,
            status=trip.status,
            stage=stage_of(trip.status),
            appointment_at=trip.appointment_at,
            requested_at=trip.created_at,
        )
        for trip, pet_name, provider in rows
    ]
