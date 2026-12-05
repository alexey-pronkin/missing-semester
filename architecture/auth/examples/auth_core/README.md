# auth_core

Общая библиотека авторизации без привязки к фреймворку: Keycloak JWT → `UserContext` → Casbin.
Адаптеры для FastAPI и Django Ninja. Описание — [rbac-auth-core.md](../../rbac-auth-core.md).

Тесты: подпись и claims JWT (`aud`, `iss`, `exp`, `alg: none`, подмена RS256 → HS256), RBAC с доменами и
наследованием ролей, адаптеры FastAPI и Ninja.

```bash
uv run --no-project --with "pyjwt[crypto]" --with casbin --with pydantic --with fastapi --with httpx \
    --with django --with django-ninja --with pytest pytest -q -p no:cacheprovider
```
