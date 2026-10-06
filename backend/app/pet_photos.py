"""A pet's profile picture: upload, view and remove.

Photos are shrunk to a small JPEG (at most 800px on the long side, usually well under
200 KB) and stored in the database, so the demo needs no separate file storage.
"""

import io
import uuid

from fastapi import APIRouter, HTTPException, Response, UploadFile, status
from PIL import Image, ImageOps, UnidentifiedImageError

from app.accounts import DB, Me, PetOut, own_pet
from app.models import Pet, PetPhoto

router = APIRouter(tags=["pet photos"])

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_PIXELS = 50_000_000  # Refuse giant or malicious images before decoding them.
MAX_SIDE = 800
ALLOWED_FORMATS = {"JPEG", "MPO", "PNG", "WEBP", "GIF"}


def shrink_to_jpeg(raw: bytes) -> bytes:
    """Turn an uploaded image into an upright, small JPEG. Raises ValueError if it isn't one."""
    try:
        image = Image.open(io.BytesIO(raw))
        if image.format not in ALLOWED_FORMATS:
            raise ValueError("Upload a JPEG, PNG, WebP or GIF photo")
        if image.width * image.height > MAX_PIXELS:
            raise ValueError("That photo is too large. Try a smaller one")
        image = ImageOps.exif_transpose(image)  # Phones store rotation separately.
        if image.mode in ("RGBA", "LA", "P"):
            image = image.convert("RGBA")
            background = Image.new("RGB", image.size, "white")
            background.paste(image, mask=image.getchannel("A"))
            image = background
        else:
            image = image.convert("RGB")
        image.thumbnail((MAX_SIDE, MAX_SIDE))
        out = io.BytesIO()
        image.save(out, "JPEG", quality=85, optimize=True)
        return out.getvalue()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise ValueError("That file isn't a photo we can read") from exc


@router.put("/pets/{pet_id}/photo", response_model=PetOut)
async def upload_photo(pet_id: uuid.UUID, file: UploadFile, me: Me, session: DB) -> Pet:
    pet = own_pet(pet_id, me, session)
    raw = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "Photos must be under 10 MB")
    try:
        data = shrink_to_jpeg(raw)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc

    if pet.photo is None:
        pet.photo = PetPhoto(location_id=pet.location_id, content_type="image/jpeg", data=data)
    else:
        pet.photo.data = data
    # A new address for each upload, so browsers don't show a cached old photo.
    pet.photo_url = f"/pets/{pet.id}/photo?v={uuid.uuid4().hex[:8]}"
    session.commit()
    return pet


@router.get("/pets/{pet_id}/photo")
def get_photo(pet_id: uuid.UUID, me: Me, session: DB) -> Response:
    pet = own_pet(pet_id, me, session)
    if pet.photo is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No photo yet")
    return Response(
        content=pet.photo.data,
        media_type=pet.photo.content_type,
        headers={"Cache-Control": "private, max-age=31536000, immutable"},
    )


@router.delete("/pets/{pet_id}/photo", response_model=PetOut)
def delete_photo(pet_id: uuid.UUID, me: Me, session: DB) -> Pet:
    pet = own_pet(pet_id, me, session)
    pet.photo = None
    pet.photo_url = None
    session.commit()
    return pet
