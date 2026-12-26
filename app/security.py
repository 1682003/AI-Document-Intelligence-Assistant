"""Supabase access-token verification for the DocuMind API.

This module is intentionally fail-closed. It supports Supabase projects using
asymmetric JWT signing keys exposed through the project's JWKS endpoint.
"""
import os
from functools import lru_cache
from uuid import UUID

import jwt
from jwt import PyJWKClient


class AuthenticationError(Exception):
    """Raised when a Supabase access token cannot be trusted."""


def _supabase_issuer() -> str:
    project_url = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
    if not project_url:
        raise AuthenticationError("Supabase authentication is not configured")
    return f"{project_url}/auth/v1"


@lru_cache(maxsize=4)
def _jwks_client(jwks_url: str) -> PyJWKClient:
    return PyJWKClient(jwks_url, cache_keys=True, lifespan=300, timeout=5)


def verify_supabase_access_token(token: str) -> dict:
    """Return the verified user's UUID and claims, or raise AuthenticationError."""
    if not token or len(token) > 16_384:
        raise AuthenticationError("Invalid access token")

    try:
        issuer = _supabase_issuer()
        jwks_url = f"{issuer}/.well-known/jwks.json"
        signing_key = _jwks_client(jwks_url).get_signing_key_from_jwt(token)

        claims = jwt.decode(
            token,
            signing_key.key,
            algorithms=["ES256", "RS256"],
            audience="authenticated",
            issuer=issuer,
            options={"require": ["exp", "iat", "sub", "iss", "aud"]},
            leeway=30,
        )

        if claims.get("role") != "authenticated":
            raise AuthenticationError("Token is not an authenticated user token")

        user_id = str(UUID(claims["sub"]))
        return {"user_id": user_id, "claims": claims}
    except AuthenticationError:
        raise
    except Exception as exc:
        raise AuthenticationError("Invalid or expired Supabase access token") from exc
