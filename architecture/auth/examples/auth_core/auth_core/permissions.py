from pathlib import Path
from typing import Protocol

import casbin

from auth_core.models import UserContext

HERE = Path(__file__).parent


class LocalPermissionProvider(Protocol):
    """Каждый сервис реализует своей ORM (SQLAlchemy / Django ORM).

    Не забудьте кеш (Redis, TTL 1-5 мин), чтобы не ходить в БД на каждый запрос.
    """

    def get_user_roles(self, user_sub: str, domain: str) -> set[str]: ...


class PermissionChecker:
    """Casbin: роль (из JWT или БД) x домен x объект x действие."""

    def __init__(
        self,
        provider: LocalPermissionProvider | None = None,
        model_path: str | Path = HERE / "model.conf",
        policy_path: str | Path = HERE / "policy.csv",
    ):
        self.enforcer = casbin.Enforcer(str(model_path), str(policy_path))
        self.provider = provider

    def load_local_roles(self, user: UserContext, domain: str) -> UserContext:
        if self.provider is not None and domain not in user.local_roles:
            user.local_roles[domain] = self.provider.get_user_roles(user.sub, domain)
        return user

    def can(self, user: UserContext, domain: str, obj: str, act: str) -> bool:
        self.load_local_roles(user, domain)
        return any(
            self.enforcer.enforce(role, domain, obj, act) for role in user.roles_in(domain)
        )
