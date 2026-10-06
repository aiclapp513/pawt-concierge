import time

from sqlalchemy import func, select

from app.models import Membership, Role, User
from tests.tokens import auth_header, make_token

MAX = {"name": "Max", "species": "dog", "breed": "Beagle", "weight_lbs": 24.5}


def test_requests_without_sign_in_are_rejected(client):
    assert client.get("/me").status_code == 401
    assert client.get("/pets").status_code == 401


def test_bad_tokens_are_rejected(client):
    expired = make_token(exp=int(time.time()) - 10)
    wrong_audience = make_token(aud="someone-else")
    wrong_issuer = make_token(iss="https://evil.example/auth/v1")
    for token in [expired, wrong_audience, wrong_issuer, "not-a-token"]:
        assert client.get("/me", headers=auth_header(token)).status_code == 401


def test_first_sign_in_creates_client_at_default_location(client, db):
    resp = client.get("/me", headers=auth_header(make_token(email="jamie@example.com")))
    assert resp.status_code == 200
    body = resp.json()
    assert body["role"] == "client"
    assert body["email"] == "jamie@example.com"
    assert body["full_name"] == "jamie"

    with db() as s:
        assert s.scalar(select(func.count()).select_from(User)) == 1
        membership = s.scalars(select(Membership)).one()
        assert membership.role == Role.CLIENT


def test_second_sign_in_reuses_the_same_user(client, db):
    token = make_token(sub="11111111-1111-1111-1111-111111111111")
    first = client.get("/me", headers=auth_header(token)).json()
    second = client.get("/me", headers=auth_header(token)).json()
    assert first["id"] == second["id"]
    with db() as s:
        assert s.scalar(select(func.count()).select_from(User)) == 1


def test_update_profile(client):
    headers = auth_header(make_token())
    resp = client.patch(
        "/me", headers=headers, json={"full_name": "Jamie Lee", "phone": "(513) 555-0142"}
    )
    assert resp.status_code == 200
    assert client.get("/me", headers=headers).json()["full_name"] == "Jamie Lee"


def test_add_list_update_delete_pet(client):
    headers = auth_header(make_token())
    created = client.post("/pets", headers=headers, json=MAX)
    assert created.status_code == 201
    pet_id = created.json()["id"]

    assert [p["name"] for p in client.get("/pets", headers=headers).json()] == ["Max"]

    updated = client.patch(f"/pets/{pet_id}", headers=headers, json={"weight_lbs": 26})
    assert updated.json()["weight_lbs"] == 26
    assert updated.json()["breed"] == "Beagle"

    assert client.delete(f"/pets/{pet_id}", headers=headers).status_code == 204
    assert client.get("/pets", headers=headers).json() == []


def test_pet_validation(client):
    headers = auth_header(make_token())
    assert client.post("/pets", headers=headers, json={"species": "dog"}).status_code == 422
    bad_weight = {**MAX, "weight_lbs": -3}
    assert client.post("/pets", headers=headers, json=bad_weight).status_code == 422


def test_clients_cannot_see_or_change_each_others_pets(client):
    alice = auth_header(make_token(email="alice@example.com"))
    bob = auth_header(make_token(email="bob@example.com"))
    pet_id = client.post("/pets", headers=alice, json=MAX).json()["id"]

    assert client.get("/pets", headers=bob).json() == []
    assert client.patch(f"/pets/{pet_id}", headers=bob, json={"name": "Rex"}).status_code == 404
    assert client.delete(f"/pets/{pet_id}", headers=bob).status_code == 404
    assert client.get("/pets", headers=alice).json()[0]["name"] == "Max"


def test_racing_first_sign_ins_reuse_the_winners_user(client, db):
    # Two requests right after sign-up both see "no user yet" and both try to create one.
    from app.auth import TokenClaims, create_client

    claims = TokenClaims(subject="22222222-2222-2222-2222-222222222222", email="race@example.com")
    with db() as first, db() as second:
        winner = create_client(first, claims)
        loser = create_client(second, claims)
        assert loser.id == winner.id
    with db() as s:
        assert s.scalar(select(func.count()).select_from(User)) == 1
        assert s.scalar(select(func.count()).select_from(Membership)) == 1
