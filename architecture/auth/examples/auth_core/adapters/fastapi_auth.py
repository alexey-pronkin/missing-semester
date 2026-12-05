"""Тонкий адаптер auth_core для FastAPI (~25 строк)."""

from typing import Annotated

from fastapi import Depends, HTTPException, Path, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from auth_core import KeycloakValidator, PermissionChecker, TokenError, UserContext

bearer = HTTPBearer(auto_error=False)


def build_auth(validator: KeycloakValidator, checker: PermissionChecker):
    def current_user(
        creds: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    ) -> UserContext:
        if creds is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Missing token")
        try:
            return validator.validate(creds.credentials)
        except TokenError:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid token") from None

    def require(obj: str, act: str, domain_param: str = "project_id", prefix: str = "project"):
        """Проверка прав в домене, взятом из path-параметра: /projects/{project_id}/..."""

        def checker_dep(
            user: Annotated[UserContext, Depends(current_user)],
            domain_id: Annotated[int, Path(alias=domain_param)],
        ) -> UserContext:
            if not checker.can(user, f"{prefix}:{domain_id}", obj, act):
                raise HTTPException(status.HTTP_403_FORBIDDEN, "Not enough permissions")
            return user

        return checker_dep

    return current_user, require
