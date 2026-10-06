"""The client's saved vet, groomer and boarding places."""

import pytest
from sqlalchemy import func, select

from app.models import Provider
from tests.tokens import auth_header, make_token

VET = {
    "kind": "vet",
    "name": "Mason Animal Hospital",
    "address": "100 Reading Rd, Mason, OH 45040",
    "phone": "(513) 555-0100",
}
GROOMER = {
    "kind": "groomer",
    "name": "Pampered Paws",
    "contact_name": "  Dana  ",
    "address": "200 Main St, Mason, OH 45040",
    "phone": "513-555-0200",
}


@pytest.fixture
def headers():
    return auth_header(make_token())


def add(client, headers, body):
    resp = client.post("/places", headers=headers, json=body)
    assert resp.status_code == 201, resp.text
    return resp.json()


def preferred_names(client, headers, kind):
    places = client.get("/places", headers=headers).json()
    return [p["name"] for p in places if p["kind"] == kind and p["preferred"]]


def test_add_and_list_places(client, headers):
    vet = add(client, headers, VET)
    assert vet["phone"] == "+15135550100"
    assert vet["preferred"] is True  # The first of a kind is the preferred one.
    assert vet["contact_name"] is None

    groomer = add(client, headers, GROOMER)
    assert groomer["contact_name"] == "Dana"
    add(client, headers, {"kind": "boarding", "name": "Happy Tails Inn", "address": "Lebanon"})

    places = client.get("/places", headers=headers).json()
    assert {p["kind"] for p in places} == {"vet", "groomer", "boarding"}
    assert all(p["preferred"] for p in places)


def test_only_one_preferred_place_per_kind(client, headers):
    first = add(client, headers, VET)
    second = add(client, headers, {**VET, "name": "Kings Vet"})
    assert second["preferred"] is False
    add(client, headers, GROOMER)

    resp = client.patch(f"/places/{second['id']}", headers=headers, json={"preferred": True})
    assert resp.json()["preferred"] is True
    assert preferred_names(client, headers, "vet") == ["Kings Vet"]
    assert preferred_names(client, headers, "groomer") == ["Pampered Paws"]

    third = add(client, headers, {**VET, "name": "Deerfield Vet", "preferred": True})
    assert third["preferred"] is True
    assert preferred_names(client, headers, "vet") == ["Deerfield Vet"]
    assert first["id"] != third["id"]


def test_edit_place(client, headers):
    groomer = add(client, headers, GROOMER)
    resp = client.patch(
        f"/places/{groomer['id']}",
        headers=headers,
        json={"contact_name": "Sam", "phone": "", "address": "300 Main St"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert (body["contact_name"], body["phone"], body["address"]) == ("Sam", None, "300 Main St")
    assert body["name"] == "Pampered Paws"


def test_changing_kind_moves_preferred(client, headers):
    vet = add(client, headers, VET)
    other_vet = add(client, headers, {**VET, "name": "Kings Vet"})
    resp = client.patch(f"/places/{vet['id']}", headers=headers, json={"kind": "boarding"})
    assert resp.json()["kind"] == "boarding"
    assert resp.json()["preferred"] is True  # Only boarding place.
    assert preferred_names(client, headers, "vet") == [other_vet["name"]]


def test_removing_preferred_promotes_the_next(client, headers, db):
    first = add(client, headers, VET)
    add(client, headers, {**VET, "name": "Kings Vet"})
    assert client.delete(f"/places/{first['id']}", headers=headers).status_code == 204
    assert preferred_names(client, headers, "vet") == ["Kings Vet"]
    with db() as s:
        # The client typed the place in and nothing else uses it, so it's gone too.
        assert s.scalar(select(func.count()).select_from(Provider)) == 1


@pytest.mark.parametrize(
    "bad",
    [
        {"kind": "spa"},
        {"name": "  "},
        {"address": ""},
        {"phone": "555"},
        {"name": "x" * 161},
    ],
)
def test_place_validation(client, headers, bad):
    resp = client.post("/places", headers=headers, json={**VET, **bad})
    assert resp.status_code == 422


def test_update_cannot_blank_required_fields(client, headers):
    vet = add(client, headers, VET)
    for bad in [{"name": None}, {"address": None}, {"kind": None}, {"phone": "12"}]:
        resp = client.patch(f"/places/{vet['id']}", headers=headers, json=bad)
        assert resp.status_code == 422, bad


def test_clients_cannot_see_or_change_each_others_places(client):
    alice = auth_header(make_token(email="alice@example.com"))
    bob = auth_header(make_token(email="bob@example.com"))
    vet = add(client, alice, VET)

    assert client.get("/places", headers=bob).json() == []
    assert client.patch(f"/places/{vet['id']}", headers=bob, json={"name": "X"}).status_code == 404
    assert client.delete(f"/places/{vet['id']}", headers=bob).status_code == 404
    # Bob's first vet is still his preferred one, unaffected by Alice's.
    assert add(client, bob, VET)["preferred"] is True
    assert preferred_names(client, alice, "vet") == [VET["name"]]


def test_places_need_sign_in(client):
    assert client.get("/places").status_code == 401
    assert client.post("/places", json=VET).status_code == 401
