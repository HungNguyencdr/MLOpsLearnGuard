"""OIDC access-token verification for the Flask API."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import jwt
from jwt import PyJWKClient


@dataclass(frozen=True)
class Principal:
    subject: str
    role: str | None


class InvalidAccessToken(ValueError):
    pass


@lru_cache(maxsize=16)
def _jwks_client(jwks_url: str) -> PyJWKClient:
    return PyJWKClient(jwks_url, cache_keys=True)


def verify_access_token(
    token: str,
    *,
    issuer: str,
    audience: str,
    jwks_url: str,
    roles_claim: str = "roles",
    advisor_role: str = "advisor",
    admin_role: str = "admin",
) -> Principal:
    """Verify signature and standard claims, then map an allowlisted role."""
    try:
        signing_key = _jwks_client(jwks_url).get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256", "ES256"],
            audience=audience,
            issuer=issuer,
            options={"require": ["exp", "iat", "sub", "iss", "aud"]},
        )
    except (jwt.PyJWTError, OSError, ValueError) as exc:
        raise InvalidAccessToken("invalid access token") from exc

    subject = claims.get("sub")
    if not isinstance(subject, str) or not subject.strip():
        raise InvalidAccessToken("invalid access token")
    roles = claims.get(roles_claim, [])
    if isinstance(roles, str):
        roles = [roles]
    if not isinstance(roles, list) or not all(isinstance(value, str) for value in roles):
        raise InvalidAccessToken("invalid access token")
    role = "admin" if admin_role in roles else "advisor" if advisor_role in roles else None
    return Principal(subject=subject, role=role)
