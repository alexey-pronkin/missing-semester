import time

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from auth_core import KeycloakValidator

ISSUER = "https://kc.example.com/realms/acme"
AUDIENCE = "billing-api"


@pytest.fixture(scope="session")
def rsa_keys():
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return private, private.public_key()


@pytest.fixture(scope="session")
def make_token(rsa_keys):
    private, _ = rsa_keys

    def _make(**overrides):
        now = int(time.time())
        payload = {
            "sub": "alice",
            "preferred_username": "alice",
            "iss": ISSUER,
            "aud": AUDIENCE,
            "iat": now,
            "exp": now + 300,
            "realm_access": {"roles": ["viewer"]},
            "resource_access": {AUDIENCE: {"roles": ["auditor"]}},
        }
        payload.update(overrides)
        return jwt.encode(payload, private, algorithm="RS256")

    return _make


@pytest.fixture(scope="session")
def public_pem(rsa_keys):
    return rsa_keys[1].public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )


@pytest.fixture(scope="session")
def validator(rsa_keys):
    return KeycloakValidator(ISSUER, AUDIENCE, key_resolver=lambda _token: rsa_keys[1])
