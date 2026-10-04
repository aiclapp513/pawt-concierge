"""Sign-in: verify Supabase access tokens and load the PAWT user behind them.

Supabase signs each access token with the project's private key. We check the
signature against the project's public keys (JWKS), so the API never needs the
Supabase secret key.
"""

import uuid
from dataclasses import dataclass
from functools import lru_cache
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_session
from app.models import Location, Membership, Role, User

bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class TokenClaims:
    subject: str
    email: str | None


@lru_cache
def jwks_client() -> jwt.PyJWKClient:
    return jwt.PyJWKClient(f"{settings.supabase_url}/auth/v1/.well-known/jwks.json")


def verify_token(token: str) -> TokenClaims:
    try:
        signing_key = jwks_client().get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token,
            signing_key.key,
            algorithms=["ES256", "RS256"],
            audience="authenticated",
            issuer=f"{settings.supabase_url}/auth/v1",
        )
    except jwt.PyJWTError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired sign-in") from exc
    return TokenClaims(subject=claims["sub"], email=claims.get("email"))


def current_claims(
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> TokenClaims:
    if creds is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sign in required")
    return verify_token(creds.credentials)


@dataclass(frozen=True)
class CurrentUser:
    user: User
    location_id: uuid.UUID
    role: Role


def create_client(session: Session, claims: TokenClaims) -> User:
    """Create a new client at the default location.

    The website loads several things at once right after sign-up, so two requests
    can race to create the same user. The loser of that race reuses the winner's row.
    """
    location = session.get(Location, uuid.UUID(settings.default_location_id))
    if location is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "No location is set up yet")
    name = (claims.email or "New client").split("@")[0]
    user = User(auth_id=claims.subject, email=claims.email, full_name=name)
    try:
        session.add(user)
        session.flush()
        session.add(Membership(user_id=user.id, location_id=location.id, role=Role.CLIENT))
        session.commit()
    except IntegrityError:
        session.rollback()
        existing = session.scalar(select(User).where(User.auth_id == claims.subject))
        if existing is None:
            raise
        return existing
    return user


def current_user(
    claims: Annotated[TokenClaims, Depends(current_claims)],
    session: Annotated[Session, Depends(get_session)],
) -> CurrentUser:
    """The signed-in user. A first sign-in creates them as a client of the default location."""
    user = session.scalar(select(User).where(User.auth_id == claims.subject))
    if user is None:
        user = create_client(session, claims)

    membership = session.scalars(
        select(Membership).where(Membership.user_id == user.id).order_by(Membership.created_at)
    ).first()
    if membership is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "No PAWT location for this account")
    return CurrentUser(user=user, location_id=membership.location_id, role=membership.role)
