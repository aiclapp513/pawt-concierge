"""Signed test tokens that look like Supabase's, plus a fake key lookup."""

import time
import uuid

import jwt
from cryptography.hazmat.primitives.asymmetric import ec

from app.config import settings

# A stand-in for Supabase's signing key, so tests can mint real, signed tokens.
SIGNING_KEY = ec.generate_private_key(ec.SECP256R1())


class FakeJWKSClient:
    def get_signing_key_from_jwt(self, token: str):
        return jwt.PyJWK.from_dict(
            {**jwt.algorithms.ECAlgorithm.to_jwk(SIGNING_KEY.public_key(), as_dict=True)},
            algorithm="ES256",
        )


def make_token(sub: str | None = None, email: str = "client@example.com", **overrides) -> str:
    claims = {
        "sub": sub or str(uuid.uuid4()),
        "email": email,
        "aud": "authenticated",
        "iss": f"{settings.supabase_url}/auth/v1",
        "exp": int(time.time()) + 3600,
        "role": "authenticated",
    }
    claims.update(overrides)
    return jwt.encode(claims, SIGNING_KEY, algorithm="ES256")


def auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}
