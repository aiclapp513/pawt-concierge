"""Database tables for PAWT Concierge.

Every business table carries ``location_id`` so one database can serve many
locations (tenants). See docs/data-model.md for the full description.
"""

import uuid
from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, declared_attr, mapped_column, relationship

from app.db import Base


def enum_column(enum_cls: type[StrEnum]) -> Enum:
    # Stored as VARCHAR + CHECK so the same migration runs on Postgres and SQLite.
    return Enum(
        enum_cls,
        native_enum=False,
        length=32,
        values_callable=lambda e: [m.value for m in e],
        validate_strings=True,
    )


class Role(StrEnum):
    PLATFORM_OWNER = "platform_owner"
    LOCATION_ADMIN = "location_admin"
    HANDLER = "handler"
    CLIENT = "client"


class PetSex(StrEnum):
    MALE = "male"
    FEMALE = "female"


class ProviderKind(StrEnum):
    VET = "vet"
    GROOMER = "groomer"
    BOARDING = "boarding"
    OTHER = "other"


class DocumentKind(StrEnum):
    VACCINATION = "vaccination"
    VET_RECORD = "vet_record"
    OTHER = "other"


class SubscriptionStatus(StrEnum):
    ACTIVE = "active"
    PAUSED = "paused"
    CANCELLED = "cancelled"
    PAST_DUE = "past_due"


class BookingMode(StrEnum):
    PAWT_BOOKS = "pawt_books"
    CLIENT_BOOKED = "client_booked"


class WaitMode(StrEnum):
    WAIT = "wait"
    DROP_AND_RETURN = "drop_and_return"


class TripStatus(StrEnum):
    REQUESTED = "requested"
    APPOINTMENT_CONFIRMED = "appointment_confirmed"
    SCHEDULED = "scheduled"
    PICKED_UP = "picked_up"
    AT_APPOINTMENT = "at_appointment"
    RETURNING = "returning"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"


class InvoiceStatus(StrEnum):
    DRAFT = "draft"
    OPEN = "open"
    PAID = "paid"
    VOID = "void"


class InvoiceLineKind(StrEnum):
    SUBSCRIPTION = "subscription"
    TRIP_MILEAGE = "trip_mileage"
    WAITING = "waiting"
    PROVIDER_CHARGE = "provider_charge"


class Channel(StrEnum):
    SMS = "sms"
    EMAIL = "email"
    IN_APP = "in_app"


class IdMixin:
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class LocationScoped(IdMixin):
    @declared_attr
    def location_id(cls) -> Mapped[uuid.UUID]:
        return mapped_column(ForeignKey("locations.id"), index=True)


# --- Tenancy and people ---------------------------------------------------


class Location(IdMixin, Base):
    __tablename__ = "locations"

    name: Mapped[str] = mapped_column(String(120))
    base_address: Mapped[str] = mapped_column(String(255))
    base_lat: Mapped[float] = mapped_column(Float)
    base_lng: Mapped[float] = mapped_column(Float)
    service_radius_miles: Mapped[float] = mapped_column(Float, default=25)
    timezone: Mapped[str] = mapped_column(String(64), default="America/New_York")
    sms_number: Mapped[str | None] = mapped_column(String(32))
    stripe_account_id: Mapped[str | None] = mapped_column(String(64))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class User(IdMixin, Base):
    __tablename__ = "users"

    auth_id: Mapped[str | None] = mapped_column(String(64), unique=True)
    full_name: Mapped[str] = mapped_column(String(120))
    phone: Mapped[str | None] = mapped_column(String(32))  # Mobile 1: gets trip texts
    phone_alt: Mapped[str | None] = mapped_column(String(32))
    email: Mapped[str | None] = mapped_column(String(255))  # Login email
    email_alt: Mapped[str | None] = mapped_column(String(255))

    memberships: Mapped[list["Membership"]] = relationship(back_populates="user")


class Membership(IdMixin, Base):
    """A user's role at one location. A platform owner sees every location."""

    __tablename__ = "memberships"
    __table_args__ = (UniqueConstraint("user_id", "location_id", "role"),)

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    location_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("locations.id"), index=True)
    role: Mapped[Role] = mapped_column(enum_column(Role))

    user: Mapped[User] = relationship(back_populates="memberships")


# --- Clients and pets -----------------------------------------------------


class Address(LocationScoped, Base):
    __tablename__ = "addresses"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    label: Mapped[str] = mapped_column(String(40), default="Home")
    line1: Mapped[str] = mapped_column(String(255))
    line2: Mapped[str | None] = mapped_column(String(255))
    city: Mapped[str] = mapped_column(String(80))
    state: Mapped[str] = mapped_column(String(2))
    zip: Mapped[str] = mapped_column(String(10))
    lat: Mapped[float | None] = mapped_column(Float)
    lng: Mapped[float | None] = mapped_column(Float)
    # The map check when saved: "found", "street" (street but not the house number) or
    # "not_found"; empty if the map couldn't be reached.
    map_status: Mapped[str | None] = mapped_column(String(16))
    # The address the map found, so the client can see it's the right place.
    found_address: Mapped[str | None] = mapped_column(String(255))
    in_service_area: Mapped[bool | None] = mapped_column(Boolean)


class Pet(LocationScoped, Base):
    __tablename__ = "pets"

    owner_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(80))
    species: Mapped[str] = mapped_column(String(40))
    breed: Mapped[str | None] = mapped_column(String(80))
    sex: Mapped[PetSex | None] = mapped_column(enum_column(PetSex))
    spayed_neutered: Mapped[bool | None] = mapped_column(Boolean)
    birth_date: Mapped[date | None] = mapped_column(Date)
    weight_lbs: Mapped[float | None] = mapped_column(Float)
    temperament: Mapped[str | None] = mapped_column(Text)
    medical_notes: Mapped[str | None] = mapped_column(Text)
    # Where the website loads the photo from; changes with each upload so browsers refetch.
    photo_url: Mapped[str | None] = mapped_column(String(500))

    photo: Mapped["PetPhoto | None"] = relationship(
        back_populates="pet", cascade="all, delete-orphan", single_parent=True
    )
    vaccinations: Mapped[list["PetVaccination"]] = relationship(
        back_populates="pet", cascade="all, delete-orphan", order_by="PetVaccination.created_at"
    )
    documents: Mapped[list["PetDocument"]] = relationship(
        back_populates="pet", cascade="all, delete-orphan", order_by="PetDocument.created_at"
    )


class PetVaccination(LocationScoped, Base):
    """One vaccine a pet has had. The certificate file, when uploaded, is a PetDocument."""

    __tablename__ = "pet_vaccinations"

    pet_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("pets.id"), index=True)
    vaccine: Mapped[str] = mapped_column(String(80))
    given_on: Mapped[date | None] = mapped_column(Date)
    expires_on: Mapped[date | None] = mapped_column(Date)
    clinic: Mapped[str | None] = mapped_column(String(160))

    pet: Mapped[Pet] = relationship(back_populates="vaccinations")


class PetPhoto(LocationScoped, Base):
    """A pet's profile picture, resized to a small JPEG and kept in the database.

    Kept in its own table so listing pets never loads image bytes.
    """

    __tablename__ = "pet_photos"

    pet_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("pets.id"), unique=True)
    content_type: Mapped[str] = mapped_column(String(40))
    data: Mapped[bytes] = mapped_column(LargeBinary)

    pet: Mapped[Pet] = relationship(back_populates="photo")


class PetDocument(LocationScoped, Base):
    """A file the client uploaded for a pet, such as a vaccine certificate or vet record.

    Kept in the database like pet photos. The file bytes load only when asked for.
    """

    __tablename__ = "pet_documents"

    pet_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("pets.id"), index=True)
    kind: Mapped[DocumentKind] = mapped_column(enum_column(DocumentKind))
    title: Mapped[str] = mapped_column(String(160))
    filename: Mapped[str] = mapped_column(String(255))
    content_type: Mapped[str] = mapped_column(String(80))
    size_bytes: Mapped[int] = mapped_column(Integer)
    data: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)
    expires_on: Mapped[date | None] = mapped_column(Date)

    pet: Mapped[Pet] = relationship(back_populates="documents")


class Provider(LocationScoped, Base):
    """A vet clinic, groomer or other store. Providers don't log in."""

    __tablename__ = "providers"

    kind: Mapped[ProviderKind] = mapped_column(enum_column(ProviderKind))
    name: Mapped[str] = mapped_column(String(160))
    address: Mapped[str] = mapped_column(String(255))
    lat: Mapped[float | None] = mapped_column(Float)
    lng: Mapped[float | None] = mapped_column(Float)
    map_status: Mapped[str | None] = mapped_column(String(16))
    found_address: Mapped[str | None] = mapped_column(String(255))
    phone: Mapped[str | None] = mapped_column(String(32))
    # Set when a client typed this place in themselves; only they can edit it.
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))


class ClientProvider(LocationScoped, Base):
    """A client's saved place, e.g. "My vet". One per kind can be the preferred one."""

    __tablename__ = "client_providers"
    __table_args__ = (UniqueConstraint("user_id", "provider_id"),)

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    provider_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("providers.id"))
    label: Mapped[str | None] = mapped_column(String(40))
    # The person the client deals with there, e.g. their groomer's name.
    contact_name: Mapped[str | None] = mapped_column(String(120))
    is_preferred: Mapped[bool] = mapped_column(Boolean, default=False)
    provider: Mapped[Provider] = relationship()


# --- Plans and subscriptions ----------------------------------------------


class Plan(LocationScoped, Base):
    """All pricing for one plan. Editable per location in admin settings."""

    __tablename__ = "plans"
    __table_args__ = (UniqueConstraint("location_id", "code"),)

    code: Mapped[str] = mapped_column(String(8))
    name: Mapped[str] = mapped_column(String(40))
    monthly_fee_cents: Mapped[int] = mapped_column(Integer)
    # 0 = every trip is charged, None = unlimited.
    included_trips_per_month: Mapped[int | None] = mapped_column(Integer)
    per_mile_cents: Mapped[int] = mapped_column(Integer, default=175)
    waiting_included: Mapped[bool] = mapped_column(Boolean, default=False)
    wait_first_block_minutes: Mapped[int] = mapped_column(Integer, default=30)
    wait_first_block_cents: Mapped[int] = mapped_column(Integer, default=1500)
    wait_extra_block_minutes: Mapped[int] = mapped_column(Integer, default=15)
    wait_extra_block_cents: Mapped[int] = mapped_column(Integer, default=1500)
    stripe_price_id: Mapped[str | None] = mapped_column(String(64))


class Subscription(LocationScoped, Base):
    __tablename__ = "subscriptions"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    plan_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("plans.id"))
    status: Mapped[SubscriptionStatus] = mapped_column(enum_column(SubscriptionStatus))
    current_period_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    current_period_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    autopay: Mapped[bool] = mapped_column(Boolean, default=True)
    stripe_subscription_id: Mapped[str | None] = mapped_column(String(64))


# --- Trips ----------------------------------------------------------------


class Trip(LocationScoped, Base):
    """One pickup, appointment and drop-off job."""

    __tablename__ = "trips"

    client_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    pet_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("pets.id"))
    provider_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("providers.id"))
    service_type: Mapped[str] = mapped_column(String(80))
    booking_mode: Mapped[BookingMode] = mapped_column(enum_column(BookingMode))
    wait_mode: Mapped[WaitMode] = mapped_column(enum_column(WaitMode))
    preferred_windows: Mapped[list | None] = mapped_column(JSON)
    appointment_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    pickup_address_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("addresses.id"))
    dropoff_address_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("addresses.id"))
    handler_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"), index=True)
    status: Mapped[TripStatus] = mapped_column(
        enum_column(TripStatus), default=TripStatus.REQUESTED
    )
    route_miles: Mapped[float | None] = mapped_column(Float)
    notes: Mapped[str | None] = mapped_column(Text)

    events: Mapped[list["TripEvent"]] = relationship(back_populates="trip")


class TripEvent(LocationScoped, Base):
    """Every status change on a trip. Also the audit log and SMS trigger."""

    __tablename__ = "trip_events"

    trip_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("trips.id"), index=True)
    status: Mapped[TripStatus] = mapped_column(enum_column(TripStatus))
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    note: Mapped[str | None] = mapped_column(Text)
    photo_url: Mapped[str | None] = mapped_column(String(500))

    trip: Mapped[Trip] = relationship(back_populates="events")


class WaitSession(LocationScoped, Base):
    """The handler's waiting timer at an appointment."""

    __tablename__ = "wait_sessions"

    trip_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("trips.id"), index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ProviderCharge(LocationScoped, Base):
    """What PAWT paid the vet or groomer. Billed to the client at cost."""

    __tablename__ = "provider_charges"

    trip_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("trips.id"), index=True)
    amount_cents: Mapped[int] = mapped_column(Integer)
    description: Mapped[str | None] = mapped_column(String(255))
    bill_photo_url: Mapped[str | None] = mapped_column(String(500))
    paid_by_pawt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    extracted_by_ai: Mapped[bool] = mapped_column(Boolean, default=False)


# --- Billing --------------------------------------------------------------


class Invoice(LocationScoped, Base):
    __tablename__ = "invoices"

    client_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    period_start: Mapped[date] = mapped_column(Date)
    period_end: Mapped[date] = mapped_column(Date)
    status: Mapped[InvoiceStatus] = mapped_column(
        enum_column(InvoiceStatus), default=InvoiceStatus.DRAFT
    )
    total_cents: Mapped[int] = mapped_column(Integer, default=0)
    stripe_invoice_id: Mapped[str | None] = mapped_column(String(64))
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    lines: Mapped[list["InvoiceLine"]] = relationship(back_populates="invoice")


class InvoiceLine(LocationScoped, Base):
    __tablename__ = "invoice_lines"

    invoice_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("invoices.id"), index=True)
    trip_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("trips.id"))
    kind: Mapped[InvoiceLineKind] = mapped_column(enum_column(InvoiceLineKind))
    description: Mapped[str] = mapped_column(String(255))
    quantity: Mapped[float] = mapped_column(Float, default=1)
    unit_cents: Mapped[int] = mapped_column(Integer)
    amount_cents: Mapped[int] = mapped_column(Integer)

    invoice: Mapped[Invoice] = relationship(back_populates="lines")


# --- Messaging ------------------------------------------------------------


class Notification(LocationScoped, Base):
    __tablename__ = "notifications"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    trip_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("trips.id"))
    channel: Mapped[Channel] = mapped_column(enum_column(Channel))
    body: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(32), default="queued")
    provider_message_id: Mapped[str | None] = mapped_column(String(64))
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class NotificationSettings(LocationScoped, Base):
    """How a client wants to hear from PAWT. No row yet means the defaults below."""

    __tablename__ = "notification_settings"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), unique=True)
    # Pickup, at the appointment, on the way home, home safe.
    trip_sms: Mapped[bool] = mapped_column(Boolean, default=True)
    trip_email: Mapped[bool] = mapped_column(Boolean, default=False)
    # The day before a trip.
    reminder_sms: Mapped[bool] = mapped_column(Boolean, default=True)
    reminder_email: Mapped[bool] = mapped_column(Boolean, default=True)
    # New invoices, payments and failed charges.
    billing_sms: Mapped[bool] = mapped_column(Boolean, default=False)
    billing_email: Mapped[bool] = mapped_column(Boolean, default=True)
    # Also send to Mobile 2 / Email 2.
    sms_to_alt_phone: Mapped[bool] = mapped_column(Boolean, default=False)
    email_to_alt_email: Mapped[bool] = mapped_column(Boolean, default=False)
