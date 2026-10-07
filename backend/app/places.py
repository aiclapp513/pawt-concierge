"""The client's saved places: their vet, groomer and boarding place.

A client can save several of each kind; one per kind is the preferred one, which trip
requests offer first. Each saved place is a link (ClientProvider) to a Provider row that
the client typed in, so places can later be shared with a provider directory.
"""

import uuid
from typing import Literal

from fastapi import APIRouter, HTTPException, Response, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app import locate
from app.accounts import DB, Me, us_mobile
from app.auth import CurrentUser
from app.geo import Maps
from app.models import ClientProvider, Location, Provider, ProviderKind, Trip

router = APIRouter(tags=["places"])

PlaceKind = Literal["vet", "groomer", "boarding"]


def us_phone(value: str | None) -> str | None:
    try:
        return us_mobile(value)
    except ValueError:
        raise ValueError("Enter a 10-digit US phone number") from None


class PlaceIn(BaseModel):
    kind: PlaceKind
    name: str = Field(min_length=1, max_length=160)
    contact_name: str | None = Field(default=None, max_length=120)
    address: str = Field(min_length=1, max_length=255)
    phone: str | None = Field(default=None, max_length=32)
    preferred: bool = False

    # Only runs on values the client sent, so an explicit null in an update is refused.
    @field_validator("kind", "name", "address")
    @classmethod
    def required(cls, v: str | None) -> str:
        if v is None or not v.strip():
            raise ValueError("This field is required")
        return v.strip()

    @field_validator("contact_name")
    @classmethod
    def blank_is_none(cls, v: str | None) -> str | None:
        if v is None:
            return None
        return v.strip() or None

    @field_validator("phone")
    @classmethod
    def valid_phone(cls, v: str | None) -> str | None:
        return us_phone(v)


class PlaceUpdate(PlaceIn):
    kind: PlaceKind | None = None
    name: str | None = Field(default=None, min_length=1, max_length=160)
    address: str | None = Field(default=None, min_length=1, max_length=255)
    preferred: bool | None = None


class PlaceOut(BaseModel):
    id: uuid.UUID
    kind: PlaceKind
    name: str
    contact_name: str | None
    address: str
    phone: str | None
    preferred: bool
    # "found" or "not_found" near PAWT on the map; None if the map couldn't be reached.
    map_status: Literal["found", "street", "not_found"] | None
    found_address: str | None

    @classmethod
    def of(cls, link: ClientProvider) -> "PlaceOut":
        p = link.provider
        return cls(
            id=link.id,
            kind=p.kind.value,
            name=p.name,
            contact_name=link.contact_name,
            address=p.address,
            phone=p.phone,
            preferred=link.is_preferred,
            map_status=p.map_status,
            found_address=p.found_address,
        )


def my_links(me: CurrentUser):
    return (
        select(ClientProvider)
        .join(ClientProvider.provider)
        .where(
            ClientProvider.user_id == me.user.id,
            ClientProvider.location_id == me.location_id,
            Provider.kind != ProviderKind.OTHER,
        )
    )


def own_place(place_id: uuid.UUID, me: CurrentUser, session: Session) -> ClientProvider:
    link = session.scalar(my_links(me).where(ClientProvider.id == place_id))
    if link is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Place not found")
    return link


def make_preferred(link: ClientProvider, me: CurrentUser, session: Session) -> None:
    """Make this the client's one preferred place of its kind."""
    same_kind = select(Provider.id).where(Provider.kind == link.provider.kind)
    session.execute(
        update(ClientProvider)
        .where(
            ClientProvider.user_id == me.user.id,
            ClientProvider.location_id == me.location_id,
            ClientProvider.provider_id.in_(same_kind),
            ClientProvider.id != link.id,
        )
        .values(is_preferred=False)
    )
    link.is_preferred = True


def links_of_kind(kind: ProviderKind, me: CurrentUser, session: Session) -> list[ClientProvider]:
    return list(
        session.scalars(
            my_links(me).where(Provider.kind == kind).order_by(ClientProvider.created_at)
        )
    )


def promote_first(kind: ProviderKind, me: CurrentUser, session: Session) -> None:
    """After the preferred place of a kind goes away, the oldest remaining one takes over."""
    remaining = links_of_kind(kind, me, session)
    if remaining:
        make_preferred(remaining[0], me, session)


@router.get("/places", response_model=list[PlaceOut])
def list_places(me: Me, session: DB) -> list[PlaceOut]:
    links = session.scalars(
        my_links(me).order_by(ClientProvider.is_preferred.desc(), ClientProvider.created_at)
    )
    return [PlaceOut.of(link) for link in links]


@router.post("/places", response_model=PlaceOut, status_code=status.HTTP_201_CREATED)
def add_place(body: PlaceIn, me: Me, session: DB, maps: Maps) -> PlaceOut:
    kind = ProviderKind(body.kind)
    first_of_kind = not links_of_kind(kind, me, session)
    provider = Provider(
        location_id=me.location_id,
        kind=kind,
        name=body.name,
        address=body.address,
        phone=body.phone,
        created_by_user_id=me.user.id,
    )
    locate.check_place(provider, session.get(Location, me.location_id), maps)
    link = ClientProvider(
        location_id=me.location_id,
        user_id=me.user.id,
        provider=provider,
        contact_name=body.contact_name,
        is_preferred=False,
    )
    session.add(link)
    session.flush()
    if body.preferred or first_of_kind:
        make_preferred(link, me, session)
    session.commit()
    return PlaceOut.of(link)


@router.patch("/places/{place_id}", response_model=PlaceOut)
def update_place(
    place_id: uuid.UUID, body: PlaceUpdate, me: Me, session: DB, maps: Maps
) -> PlaceOut:
    link = own_place(place_id, me, session)
    changes = body.model_dump(exclude_unset=True)
    provider_fields = {k: changes[k] for k in ("kind", "name", "address", "phone") if k in changes}
    old_kind, was_preferred = link.provider.kind, link.is_preferred
    if provider_fields:
        provider = link.provider
        if provider.created_by_user_id != me.user.id:
            # Not theirs to edit (e.g. a shared directory entry): give them a private copy.
            provider = Provider(
                location_id=me.location_id,
                kind=provider.kind,
                name=provider.name,
                address=provider.address,
                phone=provider.phone,
                created_by_user_id=me.user.id,
            )
            link.provider = provider
        for field, value in provider_fields.items():
            setattr(provider, field, ProviderKind(value) if field == "kind" else value)
        if "address" in provider_fields:
            locate.check_place(provider, session.get(Location, me.location_id), maps)
        if "kind" in provider_fields:
            link.is_preferred = False
    if "contact_name" in changes:
        link.contact_name = changes["contact_name"]
    session.flush()
    if changes.get("preferred") or not any(
        other.is_preferred for other in links_of_kind(link.provider.kind, me, session)
    ):
        make_preferred(link, me, session)
    if was_preferred and link.provider.kind != old_kind:
        promote_first(old_kind, me, session)
    session.commit()
    return PlaceOut.of(link)


@router.delete("/places/{place_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_place(place_id: uuid.UUID, me: Me, session: DB) -> Response:
    link = own_place(place_id, me, session)
    provider, kind, was_preferred = link.provider, link.provider.kind, link.is_preferred
    session.delete(link)
    session.flush()

    # Remove the place itself too if this client typed it in and nothing else uses it.
    in_use = session.scalar(
        select(func.count()).select_from(Trip).where(Trip.provider_id == provider.id)
    ) or session.scalar(
        select(func.count())
        .select_from(ClientProvider)
        .where(ClientProvider.provider_id == provider.id)
    )
    if provider.created_by_user_id == me.user.id and not in_use:
        session.delete(provider)

    if was_preferred:
        promote_first(kind, me, session)
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
