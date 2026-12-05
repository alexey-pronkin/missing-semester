from collections.abc import Callable
from typing import Any

import jwt
from jwt import PyJWKClient

from auth_core.models import UserContext


class TokenError(Exception):
    """Любая проблема с токеном -> 401 в адаптере фреймворка."""


KeyResolver = Callable[[str], Any]


class KeycloakValidator:
    """Проверка access token Keycloak.

    issuer:   https://kc.example.com/realms/<realm>
    JWKS:     {issuer}/protocol/openid-connect/certs
    audience: client_id вашего API (в Keycloak нужен Audience mapper,
              иначе в aud по умолчанию часто лежит только "account").
    """

    ALGORITHMS = ["RS256"]  # белый список! никогда не берём alg из заголовка токена

    def __init__(
        self,
        issuer: str,
        audience: str,
        client_id: str | None = None,
        key_resolver: KeyResolver | None = None,
        leeway: int = 10,
    ):
        self.issuer = issuer.rstrip("/")
        self.audience = audience
        self.client_id = client_id or audience
        self.leeway = leeway
        if key_resolver is None:
            # PyJWKClient кеширует ключи и сам перекачивает JWKS при ротации (новый kid)
            jwks = PyJWKClient(f"{self.issuer}/protocol/openid-connect/certs", cache_keys=True)
            key_resolver = lambda token: jwks.get_signing_key_from_jwt(token).key  # noqa: E731
        self._resolve_key = key_resolver

    def validate(self, token: str) -> UserContext:
        try:
            payload = jwt.decode(
                token,
                self._resolve_key(token),
                algorithms=self.ALGORITHMS,
                audience=self.audience,
                issuer=self.issuer,
                leeway=self.leeway,
                options={"require": ["exp", "iat", "sub", "iss", "aud"]},
            )
        except jwt.PyJWTError as exc:
            raise TokenError(str(exc)) from exc

        realm_roles = payload.get("realm_access", {}).get("roles", [])
        client_roles = (
            payload.get("resource_access", {}).get(self.client_id, {}).get("roles", [])
        )
        return UserContext(
            sub=payload["sub"],
            username=payload.get("preferred_username", ""),
            email=payload.get("email"),
            jwt_roles=set(realm_roles) | set(client_roles),
        )
