from pydantic import BaseModel, Field


class UserContext(BaseModel):
    """Единый пользователь для FastAPI и Django Ninja.

    jwt_roles   — глобальные роли из Keycloak (realm_access + resource_access[client]).
    local_roles — роли из локальной БД сервиса, привязанные к домену ("project:5").
    """

    sub: str
    username: str = ""
    email: str | None = None
    jwt_roles: set[str] = Field(default_factory=set)
    local_roles: dict[str, set[str]] = Field(default_factory=dict)

    def roles_in(self, domain: str) -> set[str]:
        return self.jwt_roles | self.local_roles.get(domain, set())
