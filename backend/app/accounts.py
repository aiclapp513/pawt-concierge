"""The signed-in client's own profile and pets."""

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import CurrentUser, current_user
from app.db import get_session
from app.models import Pet, Role

router = APIRouter(tags=["account"])

Me = Annotated[CurrentUser, Depends(current_user)]
DB = Annotated[Session, Depends(get_session)]


class ProfileOut(BaseModel):
    id: uuid.UUID
    full_name: str
    email: str | None
    phone: str | None
    role: Role
    location_id: uuid.UUID


class ProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=120)
    phone: str | None = Field(default=None, max_length=32)


class PetIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    species: str = Field(min_length=1, max_length=40)
    breed: str | None = Field(default=None, max_length=80)
    birth_date: date | None = None
    weight_lbs: float | None = Field(default=None, gt=0, lt=400)
    temperament: str | None = Field(default=None, max_length=2000)
    medical_notes: str | None = Field(default=None, max_length=2000)


class PetUpdate(PetIn):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    species: str | None = Field(default=None, min_length=1, max_length=40)


class PetOut(PetIn):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID


def profile_of(me: CurrentUser) -> ProfileOut:
    u = me.user
    return ProfileOut(
        id=u.id,
        full_name=u.full_name,
        email=u.email,
        phone=u.phone,
        role=me.role,
        location_id=me.location_id,
    )


@router.get("/me", response_model=ProfileOut)
def get_me(me: Me) -> ProfileOut:
    return profile_of(me)


@router.patch("/me", response_model=ProfileOut)
def update_me(body: ProfileUpdate, me: Me, session: DB) -> ProfileOut:
    user = session.merge(me.user)
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(user, field, value)
    session.commit()
    return profile_of(CurrentUser(user=user, location_id=me.location_id, role=me.role))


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
