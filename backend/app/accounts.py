"""The signed-in client's own profile, address, pets and vaccination records."""

import re
import uuid
from datetime import date, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import locate
from app.auth import CurrentUser, current_user
from app.db import get_session
from app.geo import Maps
from app.models import Address, Location, Pet, PetSex, PetVaccination, Role

router = APIRouter(tags=["account"])

Me = Annotated[CurrentUser, Depends(current_user)]
DB = Annotated[Session, Depends(get_session)]


EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

# A vaccine counts as "expiring soon" this many days before it runs out.
EXPIRING_SOON_DAYS = 30


def us_mobile(value: str | None) -> str | None:
    """Normalize a US phone number to +1XXXXXXXXXX, the format SMS needs. Blank means none."""
    if value is None or not value.strip():
        return None
    digits = re.sub(r"\D", "", value)
    if len(digits) == 11 and digits.startswith("1"):
        digits = digits[1:]
    if len(digits) != 10:
        raise ValueError("Enter a 10-digit US mobile number")
    return f"+1{digits}"


class AddressIn(BaseModel):
    line1: str = Field(min_length=1, max_length=255)
    line2: str | None = Field(default=None, max_length=255)
    city: str = Field(min_length=1, max_length=80)
    state: str = Field(pattern=r"^[A-Za-z]{2}$")
    zip: str = Field(pattern=r"^\d{5}(-\d{4})?$")

    @field_validator("state")
    @classmethod
    def upper_state(cls, v: str) -> str:
        return v.upper()


class AddressOut(AddressIn):
    model_config = ConfigDict(from_attributes=True)

    # "found" or "not_found" on the map; None if the map couldn't be reached.
    map_status: Literal["found", "street", "not_found"] | None = None
    found_address: str | None = None
    in_service_area: bool | None = None


class ProfileOut(BaseModel):
    id: uuid.UUID
    full_name: str
    email: str | None
    email_alt: str | None
    phone: str | None
    phone_alt: str | None
    address: AddressOut | None
    role: Role
    location_id: uuid.UUID


class ProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=120)
    phone: str | None = Field(default=None, max_length=32)
    phone_alt: str | None = Field(default=None, max_length=32)
    email_alt: str | None = Field(default=None, max_length=255)

    @field_validator("phone", "phone_alt")
    @classmethod
    def valid_phone(cls, v: str | None) -> str | None:
        return us_mobile(v)

    @field_validator("email_alt")
    @classmethod
    def valid_email(cls, v: str | None) -> str | None:
        if v is None or not v.strip():
            return None
        if not EMAIL_PATTERN.match(v.strip()):
            raise ValueError("Enter a valid email address")
        return v.strip()


class PetIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    species: str = Field(min_length=1, max_length=40)
    breed: str | None = Field(default=None, max_length=80)
    sex: PetSex | None = None
    spayed_neutered: bool | None = None
    birth_date: date | None = None
    weight_lbs: float | None = Field(default=None, gt=0, lt=400)
    temperament: str | None = Field(default=None, max_length=2000)
    medical_notes: str | None = Field(default=None, max_length=2000)

    @field_validator("birth_date")
    @classmethod
    def not_in_future(cls, v: date | None) -> date | None:
        if v is not None and v > date.today():
            raise ValueError("Date of birth can't be in the future")
        return v


class PetUpdate(PetIn):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    species: str | None = Field(default=None, min_length=1, max_length=40)


class PetOut(PetIn):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    photo_url: str | None = None


VaccineStatus = Literal["current", "expiring_soon", "expired", "no_expiry"]


def vaccine_status(expires_on: date | None, today: date | None = None) -> VaccineStatus:
    if expires_on is None:
        return "no_expiry"
    today = today or date.today()
    if expires_on < today:
        return "expired"
    if expires_on <= today + timedelta(days=EXPIRING_SOON_DAYS):
        return "expiring_soon"
    return "current"


class VaccinationIn(BaseModel):
    vaccine: str = Field(min_length=1, max_length=80)
    given_on: date | None = None
    expires_on: date | None = None
    clinic: str | None = Field(default=None, max_length=160)

    @model_validator(mode="after")
    def expires_after_given(self):
        if self.given_on and self.expires_on and self.expires_on < self.given_on:
            raise ValueError("Expiry date must be after the date given")
        return self


class VaccinationUpdate(VaccinationIn):
    vaccine: str | None = Field(default=None, min_length=1, max_length=80)


class VaccinationOut(VaccinationIn):
    id: uuid.UUID
    status: VaccineStatus

    @classmethod
    def of(cls, v: PetVaccination) -> "VaccinationOut":
        return cls(
            id=v.id,
            vaccine=v.vaccine,
            given_on=v.given_on,
            expires_on=v.expires_on,
            clinic=v.clinic,
            status=vaccine_status(v.expires_on),
        )


def home_address(me: CurrentUser, session: Session) -> Address | None:
    return session.scalar(
        select(Address)
        .where(Address.user_id == me.user.id, Address.location_id == me.location_id)
        .order_by(Address.created_at)
    )


def profile_of(me: CurrentUser, session: Session) -> ProfileOut:
    u = me.user
    address = home_address(me, session)
    return ProfileOut(
        id=u.id,
        full_name=u.full_name,
        email=u.email,
        email_alt=u.email_alt,
        phone=u.phone,
        phone_alt=u.phone_alt,
        address=AddressOut.model_validate(address) if address else None,
        role=me.role,
        location_id=me.location_id,
    )


@router.get("/me", response_model=ProfileOut)
def get_me(me: Me, session: DB) -> ProfileOut:
    return profile_of(me, session)


@router.patch("/me", response_model=ProfileOut)
def update_me(body: ProfileUpdate, me: Me, session: DB) -> ProfileOut:
    user = session.merge(me.user)
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(user, field, value)
    session.commit()
    return profile_of(CurrentUser(user=user, location_id=me.location_id, role=me.role), session)


@router.put("/me/address", response_model=ProfileOut)
def set_address(body: AddressIn, me: Me, session: DB, maps: Maps) -> ProfileOut:
    """Set the client's home address, where pickups and drop-offs happen, and check it on
    the map so the client can see it was found."""
    address = home_address(me, session)
    if address is None:
        address = Address(user_id=me.user.id, location_id=me.location_id, label="Home")
        session.add(address)
    for field, value in body.model_dump().items():
        setattr(address, field, value)
    locate.check_home(address, session.get(Location, me.location_id), maps)
    session.commit()
    return profile_of(me, session)


def own_pet(pet_id: uuid.UUID, me: CurrentUser, session: Session) -> Pet:
    # Scoped by owner AND location, so a pet from another account or location is a 404.
    pet = session.scalar(
        select(Pet).where(
            Pet.id == pet_id,
            Pet.owner_user_id == me.user.id,
            Pet.location_id == me.location_id,
        )
    )
    if pet is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Pet not found")
    return pet


@router.get("/pets", response_model=list[PetOut])
def list_pets(me: Me, session: DB) -> list[Pet]:
    return list(
        session.scalars(
            select(Pet)
            .where(Pet.owner_user_id == me.user.id, Pet.location_id == me.location_id)
            .order_by(Pet.created_at)
        )
    )


@router.get("/pets/{pet_id}", response_model=PetOut)
def get_pet(pet_id: uuid.UUID, me: Me, session: DB) -> Pet:
    return own_pet(pet_id, me, session)


@router.post("/pets", response_model=PetOut, status_code=status.HTTP_201_CREATED)
def add_pet(body: PetIn, me: Me, session: DB) -> Pet:
    pet = Pet(**body.model_dump(), owner_user_id=me.user.id, location_id=me.location_id)
    session.add(pet)
    session.commit()
    return pet


@router.patch("/pets/{pet_id}", response_model=PetOut)
def update_pet(pet_id: uuid.UUID, body: PetUpdate, me: Me, session: DB) -> Pet:
    pet = own_pet(pet_id, me, session)
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(pet, field, value)
    session.commit()
    return pet


@router.delete("/pets/{pet_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_pet(pet_id: uuid.UUID, me: Me, session: DB) -> Response:
    session.delete(own_pet(pet_id, me, session))
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def own_vaccination(
    pet_id: uuid.UUID, vaccination_id: uuid.UUID, me: CurrentUser, session: Session
) -> PetVaccination:
    pet = own_pet(pet_id, me, session)
    record = session.get(PetVaccination, vaccination_id)
    if record is None or record.pet_id != pet.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Vaccination record not found")
    return record


@router.get("/pets/{pet_id}/vaccinations", response_model=list[VaccinationOut])
def list_vaccinations(pet_id: uuid.UUID, me: Me, session: DB) -> list[VaccinationOut]:
    return [VaccinationOut.of(v) for v in own_pet(pet_id, me, session).vaccinations]


@router.post(
    "/pets/{pet_id}/vaccinations",
    response_model=VaccinationOut,
    status_code=status.HTTP_201_CREATED,
)
def add_vaccination(pet_id: uuid.UUID, body: VaccinationIn, me: Me, session: DB) -> VaccinationOut:
    pet = own_pet(pet_id, me, session)
    record = PetVaccination(**body.model_dump(), pet_id=pet.id, location_id=pet.location_id)
    session.add(record)
    session.commit()
    return VaccinationOut.of(record)


@router.patch("/pets/{pet_id}/vaccinations/{vaccination_id}", response_model=VaccinationOut)
def update_vaccination(
    pet_id: uuid.UUID,
    vaccination_id: uuid.UUID,
    body: VaccinationUpdate,
    me: Me,
    session: DB,
) -> VaccinationOut:
    record = own_vaccination(pet_id, vaccination_id, me, session)
    changes = body.model_dump(exclude_unset=True)
    given_on = changes.get("given_on", record.given_on)
    expires_on = changes.get("expires_on", record.expires_on)
    if given_on and expires_on and expires_on < given_on:
        raise HTTPException(422, "Expiry date must be after the date given")
    for field, value in changes.items():
        setattr(record, field, value)
    session.commit()
    return VaccinationOut.of(record)


@router.delete(
    "/pets/{pet_id}/vaccinations/{vaccination_id}", status_code=status.HTTP_204_NO_CONTENT
)
def delete_vaccination(
    pet_id: uuid.UUID, vaccination_id: uuid.UUID, me: Me, session: DB
) -> Response:
    session.delete(own_vaccination(pet_id, vaccination_id, me, session))
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
