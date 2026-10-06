"""The client's Documents tab: files uploaded for their pets, and their invoices.

Files are kept in the database like pet photos, so the demo needs no file storage. Only
PDFs and photos are accepted, checked by their contents rather than their names.
"""

import uuid
from datetime import date, datetime
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, File, Form, HTTPException, Response, UploadFile, status
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload, undefer

from app.accounts import DB, Me, own_pet
from app.auth import CurrentUser
from app.models import DocumentKind, Invoice, InvoiceStatus, Pet, PetDocument

router = APIRouter(tags=["documents"])

MAX_DOCUMENT_BYTES = 10 * 1024 * 1024

# What a file's first bytes look like, for each type we accept.
SIGNATURES = [
    (b"%PDF-", "application/pdf"),
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"\x89PNG\r\n\x1a\n", "image/png"),
]


def sniff_type(raw: bytes) -> str | None:
    for magic, content_type in SIGNATURES:
        if raw.startswith(magic):
            return content_type
    if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "image/webp"
    return None


class DocumentOut(BaseModel):
    id: uuid.UUID
    pet_id: uuid.UUID
    pet_name: str
    kind: DocumentKind
    title: str
    filename: str
    content_type: str
    size_bytes: int
    expires_on: date | None
    uploaded_at: datetime
    file_url: str

    @classmethod
    def of(cls, doc: PetDocument, pet: Pet) -> "DocumentOut":
        return cls(
            id=doc.id,
            pet_id=pet.id,
            pet_name=pet.name,
            kind=doc.kind,
            title=doc.title,
            filename=doc.filename,
            content_type=doc.content_type,
            size_bytes=doc.size_bytes,
            expires_on=doc.expires_on,
            uploaded_at=doc.created_at,
            file_url=f"/pets/{pet.id}/documents/{doc.id}/file",
        )


class DocumentDetails(BaseModel):
    kind: DocumentKind
    title: str = Field(min_length=1, max_length=160)
    expires_on: date | None = None


def own_document(
    pet_id: uuid.UUID, doc_id: uuid.UUID, me: CurrentUser, session: Session
) -> tuple[Pet, PetDocument]:
    pet = own_pet(pet_id, me, session)
    doc = session.scalar(
        select(PetDocument).where(PetDocument.id == doc_id, PetDocument.pet_id == pet.id)
    )
    if doc is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found")
    return pet, doc


@router.get("/documents", response_model=list[DocumentOut])
def list_documents(me: Me, session: DB) -> list[DocumentOut]:
    rows = session.execute(
        select(PetDocument, Pet)
        .join(Pet, PetDocument.pet_id == Pet.id)
        .where(Pet.owner_user_id == me.user.id, Pet.location_id == me.location_id)
        .order_by(PetDocument.created_at.desc())
    )
    return [DocumentOut.of(doc, pet) for doc, pet in rows]


@router.post(
    "/pets/{pet_id}/documents", response_model=DocumentOut, status_code=status.HTTP_201_CREATED
)
async def upload_document(
    pet_id: uuid.UUID,
    me: Me,
    session: DB,
    file: Annotated[UploadFile, File()],
    kind: Annotated[str, Form()],
    title: Annotated[str, Form()] = "",
    expires_on: Annotated[str, Form()] = "",
) -> DocumentOut:
    pet = own_pet(pet_id, me, session)
    filename = (file.filename or "document").rsplit("/", 1)[-1].rsplit("\\", 1)[-1][:255]
    try:
        details = DocumentDetails(
            kind=kind,
            title=title.strip() or filename.rsplit(".", 1)[0][:160] or "Document",
            expires_on=expires_on or None,
        )
    except ValidationError as exc:
        message = exc.errors()[0]["msg"].removeprefix("Value error, ")
        raise HTTPException(422, message) from exc

    raw = await file.read(MAX_DOCUMENT_BYTES + 1)
    if len(raw) > MAX_DOCUMENT_BYTES:
        raise HTTPException(413, "Documents must be under 10 MB")
    content_type = sniff_type(raw)
    if content_type is None:
        raise HTTPException(422, "Upload a PDF or a photo (JPEG, PNG or WebP)")

    doc = PetDocument(
        location_id=pet.location_id,
        pet_id=pet.id,
        kind=details.kind,
        title=details.title,
        filename=filename,
        content_type=content_type,
        size_bytes=len(raw),
        data=raw,
        expires_on=details.expires_on,
    )
    session.add(doc)
    session.commit()
    return DocumentOut.of(doc, pet)


@router.get("/pets/{pet_id}/documents/{doc_id}/file")
def view_document(pet_id: uuid.UUID, doc_id: uuid.UUID, me: Me, session: DB) -> Response:
    pet = own_pet(pet_id, me, session)
    doc = session.scalar(
        select(PetDocument)
        .options(undefer(PetDocument.data))
        .where(PetDocument.id == doc_id, PetDocument.pet_id == pet.id)
    )
    if doc is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found")
    return Response(
        content=doc.data,
        media_type=doc.content_type,
        headers={
            "Content-Disposition": f"inline; filename*=UTF-8''{quote(doc.filename)}",
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.delete("/pets/{pet_id}/documents/{doc_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(pet_id: uuid.UUID, doc_id: uuid.UUID, me: Me, session: DB) -> Response:
    _, doc = own_document(pet_id, doc_id, me, session)
    session.delete(doc)
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- Invoices -------------------------------------------------------------


class InvoiceLineOut(BaseModel):
    description: str
    quantity: float
    unit_cents: int
    amount_cents: int


class InvoiceOut(BaseModel):
    id: uuid.UUID
    period_start: date
    period_end: date
    status: InvoiceStatus
    total_cents: int
    sent_at: datetime | None
    paid_at: datetime | None
    lines: list[InvoiceLineOut]

    model_config = {"from_attributes": True}


@router.get("/invoices", response_model=list[InvoiceOut])
def list_invoices(me: Me, session: DB) -> list[Invoice]:
    # Drafts are still being put together by PAWT, so clients only see sent invoices.
    return list(
        session.scalars(
            select(Invoice)
            .options(selectinload(Invoice.lines))
            .where(
                Invoice.client_user_id == me.user.id,
                Invoice.location_id == me.location_id,
                Invoice.status != InvoiceStatus.DRAFT,
            )
            .order_by(Invoice.period_start.desc())
        )
    )
