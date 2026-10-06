"""Pet profile pictures."""

import io

import pytest
from PIL import Image
from sqlalchemy import func, select

from app.models import PetPhoto
from app.pet_photos import MAX_SIDE, shrink_to_jpeg
from tests.tokens import auth_header, make_token


def image_bytes(fmt="PNG", size=(1600, 1200), mode="RGB", exif_orientation=None) -> bytes:
    image = Image.new(mode, size, "orange")
    out = io.BytesIO()
    kwargs = {}
    if exif_orientation:
        exif = Image.Exif()
        exif[0x0112] = exif_orientation
        kwargs["exif"] = exif
    image.save(out, fmt, **kwargs)
    return out.getvalue()


@pytest.fixture
def headers():
    return auth_header(make_token())


@pytest.fixture
def pet_id(client, headers):
    return client.post("/pets", headers=headers, json={"name": "Max", "species": "Dog"}).json()[
        "id"
    ]


def upload(client, headers, pet_id, data, name="max.png", content_type="image/png"):
    return client.put(
        f"/pets/{pet_id}/photo", headers=headers, files={"file": (name, data, content_type)}
    )


def test_shrink_makes_a_small_jpeg():
    out = Image.open(io.BytesIO(shrink_to_jpeg(image_bytes(size=(4000, 3000)))))
    assert out.format == "JPEG"
    assert max(out.size) == MAX_SIDE
    assert out.size == (800, 600)


def test_shrink_turns_phone_photos_upright():
    # Orientation 6 means "rotate 90°": a wide sensor image that should display tall.
    raw = image_bytes("JPEG", size=(1200, 800), exif_orientation=6)
    out = Image.open(io.BytesIO(shrink_to_jpeg(raw)))
    assert out.height > out.width


def test_shrink_flattens_transparent_images():
    out = Image.open(io.BytesIO(shrink_to_jpeg(image_bytes(mode="RGBA", size=(100, 100)))))
    assert out.mode == "RGB"


def test_shrink_rejects_non_images():
    with pytest.raises(ValueError):
        shrink_to_jpeg(b"%PDF-1.7 not a photo")


def test_upload_view_replace_and_remove_photo(client, headers, pet_id):
    assert client.get(f"/pets/{pet_id}", headers=headers).json()["photo_url"] is None

    first = upload(client, headers, pet_id, image_bytes())
    assert first.status_code == 200
    first_url = first.json()["photo_url"]
    assert first_url.startswith(f"/pets/{pet_id}/photo?v=")

    photo = client.get(first_url, headers=headers)
    assert photo.status_code == 200
    assert photo.headers["content-type"] == "image/jpeg"
    assert Image.open(io.BytesIO(photo.content)).format == "JPEG"

    second = upload(client, headers, pet_id, image_bytes("JPEG"), "max.jpg", "image/jpeg")
    assert second.json()["photo_url"] != first_url  # new address so browsers refetch

    removed = client.delete(f"/pets/{pet_id}/photo", headers=headers)
    assert removed.json()["photo_url"] is None
    assert client.get(f"/pets/{pet_id}/photo", headers=headers).status_code == 404


def test_listing_pets_includes_photo_url(client, headers, pet_id):
    upload(client, headers, pet_id, image_bytes())
    assert client.get("/pets", headers=headers).json()[0]["photo_url"]


def test_non_image_upload_is_rejected(client, headers, pet_id):
    resp = upload(client, headers, pet_id, b"hello", "notes.txt", "text/plain")
    assert resp.status_code == 422
    assert "photo" in resp.json()["detail"]


def test_oversized_upload_is_rejected(client, headers, pet_id, monkeypatch):
    monkeypatch.setattr("app.pet_photos.MAX_UPLOAD_BYTES", 100)
    assert upload(client, headers, pet_id, image_bytes()).status_code == 413


def test_other_clients_cannot_see_or_change_photo(client, headers, pet_id):
    upload(client, headers, pet_id, image_bytes())
    other = auth_header(make_token())
    assert client.get(f"/pets/{pet_id}/photo", headers=other).status_code == 404
    assert upload(client, other, pet_id, image_bytes()).status_code == 404
    assert client.delete(f"/pets/{pet_id}/photo", headers=other).status_code == 404


def test_photo_requires_sign_in(client, pet_id):
    assert client.get(f"/pets/{pet_id}/photo").status_code == 401


def test_deleting_pet_removes_photo(client, headers, pet_id, db):
    upload(client, headers, pet_id, image_bytes())
    client.delete(f"/pets/{pet_id}", headers=headers)
    with db() as s:
        assert s.scalar(select(func.count()).select_from(PetPhoto)) == 0
