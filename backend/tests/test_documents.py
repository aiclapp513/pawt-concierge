"""The client's Documents tab (pet files and invoices) and Trips tab."""

import uuid
from datetime import UTC, date, datetime

import pytest
from sqlalchemy import func, select

from app import documents
from app.config import settings
from app.models import (
    Address,
    BookingMode,
    Invoice,
    InvoiceLine,
    InvoiceLineKind,
    InvoiceStatus,
    PetDocument,
    Provider,
    ProviderKind,
    Trip,
    TripStatus,
    WaitMode,
)
from app.trips import stage_of
from tests.tokens import auth_header, make_token

PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
LOCATION = uuid.UUID(settings.default_location_id)


@pytest.fixture
def headers():
    return auth_header(make_token())


@pytest.fixture
def pet_id(client, headers):
    resp = client.post("/pets", headers=headers, json={"name": "Max", "species": "Dog"})
    return resp.json()["id"]


def upload(client, headers, pet_id, data=PDF, name="rabies.pdf", **form):
    fields = {"kind": "vaccination", **form}
    return client.post(
        f"/pets/{pet_id}/documents",
        headers=headers,
        files={"file": (name, data, "application/octet-stream")},
        data=fields,
    )


def test_upload_list_view_and_remove_a_document(client, headers, pet_id):
    resp = upload(client, headers, pet_id, title="Rabies certificate", expires_on="2027-05-01")
    assert resp.status_code == 201, resp.text
    doc = resp.json()
    assert doc["title"] == "Rabies certificate"
    assert doc["pet_name"] == "Max"
    assert doc["content_type"] == "application/pdf"
    assert doc["size_bytes"] == len(PDF)
    assert doc["expires_on"] == "2027-05-01"

    listed = client.get("/documents", headers=headers).json()
    assert [d["id"] for d in listed] == [doc["id"]]

    file = client.get(doc["file_url"], headers=headers)
    assert file.status_code == 200
    assert file.content == PDF
    assert file.headers["content-type"] == "application/pdf"
    assert "rabies.pdf" in file.headers["content-disposition"]

    assert (
        client.delete(f"/pets/{pet_id}/documents/{doc['id']}", headers=headers).status_code == 204
    )
    assert client.get("/documents", headers=headers).json() == []


def test_title_defaults_to_the_file_name(client, headers, pet_id):
    doc = upload(client, headers, pet_id, data=PNG, name="vet visit.png", kind="vet_record").json()
    assert doc["title"] == "vet visit"
    assert doc["content_type"] == "image/png"


@pytest.mark.parametrize(
    ("data", "form"),
    [
        (b"<html><script>alert(1)</script>", {}),  # Not a PDF or photo, whatever its name.
        (PDF, {"kind": "passport"}),
        (PDF, {"expires_on": "not-a-date"}),
        (PDF, {"title": "x" * 161}),
    ],
)
def test_document_validation(client, headers, pet_id, data, form):
    assert upload(client, headers, pet_id, data=data, **form).status_code == 422


def test_documents_must_be_under_the_size_limit(client, headers, pet_id, monkeypatch):
    monkeypatch.setattr(documents, "MAX_DOCUMENT_BYTES", 10)
    assert upload(client, headers, pet_id).status_code == 413


def test_removing_a_pet_removes_its_documents(client, headers, pet_id, db):
    upload(client, headers, pet_id)
    client.delete(f"/pets/{pet_id}", headers=headers)
    with db() as s:
        assert s.scalar(select(func.count()).select_from(PetDocument)) == 0


def test_clients_cannot_see_each_others_documents(client, pet_id, headers):
    doc = upload(client, headers, pet_id).json()
    bob = auth_header(make_token(email="bob@example.com"))
    assert client.get("/documents", headers=bob).json() == []
    assert client.get(doc["file_url"], headers=bob).status_code == 404
    assert upload(client, bob, pet_id).status_code == 404
    assert client.delete(f"/pets/{pet_id}/documents/{doc['id']}", headers=bob).status_code == 404

    # A real document id under another of the owner's pets is still a 404.
    other_pet = client.post("/pets", headers=headers, json={"name": "Bella", "species": "Cat"})
    url = f"/pets/{other_pet.json()['id']}/documents/{doc['id']}/file"
    assert client.get(url, headers=headers).status_code == 404


def test_documents_tab_needs_sign_in(client):
    assert client.get("/documents").status_code == 401
    assert client.get("/invoices").status_code == 401
    assert client.get("/trips").status_code == 401


def add_invoice(db, user_id, status, start):
    with db() as s:
        invoice = Invoice(
            location_id=LOCATION,
            client_user_id=user_id,
            period_start=start,
            period_end=start.replace(day=28),
            status=status,
            total_cents=6650,
        )
        invoice.lines.append(
            InvoiceLine(
                location_id=LOCATION,
                kind=InvoiceLineKind.SUBSCRIPTION,
                description="Plan B monthly",
                unit_cents=4000,
                amount_cents=4000,
            )
        )
        s.add(invoice)
        s.commit()


def test_clients_see_their_sent_invoices_newest_first(client, headers, db):
    me = uuid.UUID(client.get("/me", headers=headers).json()["id"])
    add_invoice(db, me, InvoiceStatus.PAID, date(2026, 9, 1))
    add_invoice(db, me, InvoiceStatus.OPEN, date(2026, 10, 1))
    add_invoice(db, me, InvoiceStatus.DRAFT, date(2026, 11, 1))
    bob = auth_header(make_token(email="bob@example.com"))
    client.get("/me", headers=bob)

    invoices = client.get("/invoices", headers=headers).json()
    assert [i["status"] for i in invoices] == ["open", "paid"]
    assert invoices[0]["lines"][0]["description"] == "Plan B monthly"
    assert client.get("/invoices", headers=bob).json() == []


@pytest.mark.parametrize(
    ("trip_status", "stage"),
    [
        (TripStatus.REQUESTED, "upcoming"),
        (TripStatus.SCHEDULED, "upcoming"),
        (TripStatus.PICKED_UP, "in_progress"),
        (TripStatus.RETURNING, "in_progress"),
        (TripStatus.DELIVERED, "past"),
        (TripStatus.CANCELLED, "past"),
    ],
)
def test_trip_stages(trip_status, stage):
    assert stage_of(trip_status) == stage


def test_clients_see_their_own_trips(client, headers, pet_id, db):
    me = uuid.UUID(client.get("/me", headers=headers).json()["id"])
    with db() as s:
        home = Address(
            location_id=LOCATION,
            user_id=me,
            label="Home",
            line1="1 Main St",
            city="Mason",
            state="OH",
            zip="45040",
        )
        vet = Provider(location_id=LOCATION, kind=ProviderKind.VET, name="Mason Vet", address="x")
        s.add_all([home, vet])
        s.flush()
        s.add(
            Trip(
                location_id=LOCATION,
                client_user_id=me,
                pet_id=uuid.UUID(pet_id),
                provider_id=vet.id,
                service_type="Checkup",
                booking_mode=BookingMode.PAWT_BOOKS,
                wait_mode=WaitMode.WAIT,
                appointment_at=datetime(2026, 10, 20, 14, 0, tzinfo=UTC),
                pickup_address_id=home.id,
                dropoff_address_id=home.id,
                status=TripStatus.PICKED_UP,
            )
        )
        s.commit()

    trips = client.get("/trips", headers=headers).json()
    assert len(trips) == 1
    assert trips[0]["pet_name"] == "Max"
    assert trips[0]["provider_name"] == "Mason Vet"
    assert trips[0]["stage"] == "in_progress"
    bob = auth_header(make_token(email="bob@example.com"))
    assert client.get("/trips", headers=bob).json() == []
