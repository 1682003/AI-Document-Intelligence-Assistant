import time
from types import SimpleNamespace
from uuid import uuid4

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from app import security


@pytest.fixture
def signing_key():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture
def configured_supabase(monkeypatch, signing_key):
    project_url = "https://example-project.supabase.co"
    issuer = f"{project_url}/auth/v1"
    user_id = str(uuid4())

    monkeypatch.setenv("SUPABASE_URL", project_url)
    monkeypatch.setattr(
        security,
        "_jwks_client",
        lambda _url: SimpleNamespace(
            get_signing_key_from_jwt=lambda _token: SimpleNamespace(key=signing_key.public_key())
        ),
    )

    def make_token(**overrides):
        now = int(time.time())
        claims = {
            "sub": user_id,
            "iss": issuer,
            "aud": "authenticated",
            "role": "authenticated",
            "iat": now,
            "exp": now + 300,
        }
        claims.update(overrides)
        return jwt.encode(claims, signing_key, algorithm="RS256", headers={"kid": "test-key"})

    return user_id, make_token


def test_valid_supabase_access_token_returns_user(configured_supabase):
    user_id, make_token = configured_supabase

    result = security.verify_supabase_access_token(make_token())

    assert result["user_id"] == user_id
    assert result["claims"]["role"] == "authenticated"


@pytest.mark.parametrize(
    "claims",
    [
        {"role": "anon"},
        {"aud": "other-audience"},
        {"iss": "https://attacker.example/auth/v1"},
        {"sub": "not-a-uuid"},
    ],
)
def test_invalid_supabase_claims_are_rejected(configured_supabase, claims):
    _user_id, make_token = configured_supabase

    with pytest.raises(security.AuthenticationError):
        security.verify_supabase_access_token(make_token(**claims))


def test_expired_supabase_access_token_is_rejected(configured_supabase):
    _user_id, make_token = configured_supabase

    with pytest.raises(security.AuthenticationError):
        security.verify_supabase_access_token(make_token(exp=int(time.time()) - 120))


def test_missing_supabase_configuration_fails_closed(monkeypatch):
    monkeypatch.delenv("SUPABASE_URL", raising=False)

    with pytest.raises(security.AuthenticationError):
        security.verify_supabase_access_token("not-a-real-token")


@pytest.mark.parametrize("token", ["", "x" * 16_385, "not-a-jwt"])
def test_malformed_or_oversized_tokens_are_rejected(configured_supabase, token):
    with pytest.raises(security.AuthenticationError):
        security.verify_supabase_access_token(token)
