import base64
import hashlib
import hmac
import json
import time

import pytest

from conftest import AUDIENCE, ISSUER
from auth_core import TokenError


def b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def test_valid_token_collects_realm_and_client_roles(validator, make_token):
    user = validator.validate(make_token())
    assert user.sub == "alice"
    assert user.jwt_roles == {"viewer", "auditor"}


@pytest.mark.parametrize(
    "overrides",
    [
        {"aud": "mail-api"},  # токен выдан другому сервису
        {"iss": "https://evil.example.com/realms/acme"},
        {"exp": int(time.time()) - 3600},  # протух
    ],
    ids=["wrong-aud", "wrong-iss", "expired"],
)
def test_rejects_bad_claims(validator, make_token, overrides):
    with pytest.raises(TokenError):
        validator.validate(make_token(**overrides))


def test_rejects_alg_none(validator):
    header = b64(json.dumps({"alg": "none", "typ": "JWT"}).encode())
    now = int(time.time())
    body = b64(
        json.dumps(
            {"sub": "x", "iss": ISSUER, "aud": AUDIENCE, "iat": now, "exp": now + 60}
        ).encode()
    )
    with pytest.raises(TokenError):
        validator.validate(f"{header}.{body}.")


def test_rejects_hs256_key_confusion(validator, public_pem):
    """Атака: подписать HS256, используя ПУБЛИЧНЫЙ ключ как HMAC-секрет."""
    header = b64(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    now = int(time.time())
    body = b64(
        json.dumps(
            {"sub": "admin", "iss": ISSUER, "aud": AUDIENCE, "iat": now, "exp": now + 60,
             "realm_access": {"roles": ["admin"]}}
        ).encode()
    )
    sig = b64(hmac.new(public_pem, f"{header}.{body}".encode(), hashlib.sha256).digest())
    with pytest.raises(TokenError):
        validator.validate(f"{header}.{body}.{sig}")
