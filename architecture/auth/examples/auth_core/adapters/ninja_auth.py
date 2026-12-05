"""Тонкий адаптер auth_core для Django Ninja."""

from ninja.errors import HttpError
from ninja.security import HttpBearer

from auth_core import KeycloakValidator, PermissionChecker, TokenError, UserContext


class KeycloakNinjaAuth(HttpBearer):
    def __init__(self, validator: KeycloakValidator):
        super().__init__()
        self.validator = validator

    def authenticate(self, request, token: str) -> UserContext | None:
        try:
            return self.validator.validate(token)  # -> request.auth
        except TokenError:
            return None  # -> 401


def ensure_can(checker: PermissionChecker, request, domain: str, obj: str, act: str) -> None:
    """Вызывать в начале хендлера или в сервисном слое."""
    user: UserContext = request.auth
    if not checker.can(user, domain, obj, act):
        raise HttpError(403, "Not enough permissions")
