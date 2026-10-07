"""Client contact details, home address, pet profile fields and vaccination records."""

from datetime import date, timedelta

import pytest

from app.accounts import us_mobile, vaccine_status
from tests.tokens import auth_header, make_token

HOME = {"line1": "123 Main St", "line2": "Apt 4", "city": "Mason", "state": "oh", "zip": "45040"}


@pytest.fixture
def headers():
    return auth_header(make_token())


@pytest.fixture
def pet_id(client, headers):
    resp = client.post("/pets", headers=headers, json={"name": "Max", "species": "Dog"})
    return resp.json()["id"]


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("(513) 555-0142", "+15135550142"),
        ("513.555.0142", "+15135550142"),
        ("+1 513 555 0142", "+15135550142"),
        ("", None),
        (None, None),
    ],
)
def test_us_mobile_normalizes(raw, expected):
    assert us_mobile(raw) == expected


@pytest.mark.parametrize("raw", ["555", "513555014", "44 20 7946 0958"])
def test_us_mobile_rejects_non_us_numbers(raw):
    with pytest.raises(ValueError):
        us_mobile(raw)


def test_update_contact_details(client, headers):
    resp = client.patch(
        "/me",
        headers=headers,
        json={
            "full_name": "Jamie Lee",
            "phone": "513-555-0142",
            "phone_alt": "513 555 0199",
            "email_alt": "jamie.work@example.com",
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["phone"] == "+15135550142"
    assert body["phone_alt"] == "+15135550199"
    assert body["email_alt"] == "jamie.work@example.com"
    # Blank clears an optional field.
    cleared = client.patch("/me", headers=headers, json={"phone_alt": ""}).json()
    assert cleared["phone_alt"] is None


@pytest.mark.parametrize(
    "bad", [{"phone": "555"}, {"phone_alt": "12"}, {"email_alt": "not-an-email"}]
)
def test_bad_contact_details_are_rejected(client, headers, bad):
    assert client.patch("/me", headers=headers, json=bad).status_code == 422


def test_set_and_change_home_address(client, headers):
    assert client.get("/me", headers=headers).json()["address"] is None
    first = client.put("/me/address", headers=headers, json=HOME)
    assert first.status_code == 200
    saved = first.json()["address"]
    assert {k: saved[k] for k in HOME} == {**HOME, "state": "OH"}

    moved = client.put(
        "/me/address", headers=headers, json={**HOME, "line1": "9 Oak Ave", "line2": None}
    )
    assert moved.json()["address"]["line1"] == "9 Oak Ave"
    assert moved.json()["address"]["line2"] is None


@pytest.mark.parametrize("bad", [{"state": "Ohio"}, {"zip": "4504"}, {"line1": ""}])
def test_bad_address_is_rejected(client, headers, bad):
    assert client.put("/me/address", headers=headers, json={**HOME, **bad}).status_code == 422


def test_addresses_are_per_client(client, headers):
    client.put("/me/address", headers=headers, json=HOME)
    other = auth_header(make_token())
    assert client.get("/me", headers=other).json()["address"] is None


def test_pet_profile_fields(client, headers):
    resp = client.post(
        "/pets",
        headers=headers,
        json={
            "name": "Luna",
            "species": "Cat",
            "sex": "female",
            "spayed_neutered": True,
            "birth_date": "2022-05-01",
        },
    )
    assert resp.status_code == 201
    pet = client.get(f"/pets/{resp.json()['id']}", headers=headers).json()
    assert (pet["sex"], pet["spayed_neutered"], pet["birth_date"]) == ("female", True, "2022-05-01")


def test_pet_birth_date_cannot_be_in_future(client, headers):
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    resp = client.post(
        "/pets", headers=headers, json={"name": "Max", "species": "Dog", "birth_date": tomorrow}
    )
    assert resp.status_code == 422


def test_pet_sex_must_be_known_value(client, headers):
    resp = client.post("/pets", headers=headers, json={"name": "Max", "species": "Dog", "sex": "x"})
    assert resp.status_code == 422


def test_vaccine_status():
    today = date(2026, 10, 6)
    assert vaccine_status(None, today) == "no_expiry"
    assert vaccine_status(date(2026, 10, 5), today) == "expired"
    assert vaccine_status(today, today) == "expiring_soon"
    assert vaccine_status(date(2026, 11, 5), today) == "expiring_soon"
    assert vaccine_status(date(2026, 11, 6), today) == "current"


def test_vaccination_crud(client, headers, pet_id):
    url = f"/pets/{pet_id}/vaccinations"
    next_year = (date.today() + timedelta(days=365)).isoformat()
    created = client.post(
        url,
        headers=headers,
        json={
            "vaccine": "Rabies",
            "given_on": date.today().isoformat(),
            "expires_on": next_year,
            "clinic": "Mason Animal Clinic",
        },
    )
    assert created.status_code == 201
    record = created.json()
    assert record["status"] == "current"

    client.post(url, headers=headers, json={"vaccine": "Bordetella"})
    listed = client.get(url, headers=headers).json()
    assert [v["vaccine"] for v in listed] == ["Rabies", "Bordetella"]
    assert listed[1]["status"] == "no_expiry"

    yesterday = (date.today() - timedelta(days=1)).isoformat()
    updated = client.patch(f"{url}/{record['id']}", headers=headers, json={"expires_on": yesterday})
    assert updated.status_code == 422  # expires before it was given

    updated = client.patch(f"{url}/{record['id']}", headers=headers, json={"clinic": "Kings Vet"})
    assert updated.json()["clinic"] == "Kings Vet"

    assert client.delete(f"{url}/{record['id']}", headers=headers).status_code == 204
    assert len(client.get(url, headers=headers).json()) == 1


def test_expiry_before_given_is_rejected(client, headers, pet_id):
    resp = client.post(
        f"/pets/{pet_id}/vaccinations",
        headers=headers,
        json={"vaccine": "DHPP", "given_on": "2026-05-01", "expires_on": "2026-04-01"},
    )
    assert resp.status_code == 422


def test_deleting_a_pet_removes_its_vaccinations(client, headers, pet_id):
    client.post(f"/pets/{pet_id}/vaccinations", headers=headers, json={"vaccine": "Rabies"})
    assert client.delete(f"/pets/{pet_id}", headers=headers).status_code == 204
    assert client.get(f"/pets/{pet_id}/vaccinations", headers=headers).status_code == 404


def test_other_clients_cannot_see_or_change_vaccinations(client, headers, pet_id):
    url = f"/pets/{pet_id}/vaccinations"
    record = client.post(url, headers=headers, json={"vaccine": "Rabies"}).json()
    other = auth_header(make_token())
    assert client.get(url, headers=other).status_code == 404
    assert client.post(url, headers=other, json={"vaccine": "Lyme"}).status_code == 404
    assert client.delete(f"{url}/{record['id']}", headers=other).status_code == 404


def test_vaccination_must_belong_to_the_pet_in_the_url(client, headers, pet_id):
    other_pet = client.post("/pets", headers=headers, json={"name": "Luna", "species": "Cat"})
    record = client.post(
        f"/pets/{pet_id}/vaccinations", headers=headers, json={"vaccine": "Rabies"}
    ).json()
    resp = client.delete(
        f"/pets/{other_pet.json()['id']}/vaccinations/{record['id']}", headers=headers
    )
    assert resp.status_code == 404
