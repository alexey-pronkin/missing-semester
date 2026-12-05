# Backend: FastAPI, Django, Go, Rust

Заметки по бэкенду. К каждой теме есть пример, который запускается и проверяется тестами, в [examples](examples).

| # | Тема | О чём |
|---|---|---|
| 1 | [Dependency Injection](01-dependency-injection.md) | `Depends`, `yield`, overrides; чем заменяют DI в Django |
| 2 | [Content-Type](02-content-type.md) | как задаётся, кто проверяет, какие ошибки (400/415/422/500) |
| 3 | [DRF vs Django Ninja](03-drf-vs-django-ninja.md) | сравнение, совместная работа, план миграции |
| 4 | [Сессии](04-sessions.md) | память vs Redis, Django и FastAPI |
| 5 | [Структура проекта](05-project-structure.md) | package by feature, service/repository, HackSoft styleguide, hexagonal |
| 6 | [N+1 в ORM](06-orm-n-plus-1.md) | `select_related`, `prefetch_related`, тесты на число запросов |
| 7 | [OpenAPI](07-openapi.md) | operationId, теги, ошибки, схемы, контракт в CI |
| 8 | [Go и Rust](08-go-and-rust.md) | карта замен, один эндпоинт на Huma и Axum |

## Примеры

| Пример | Запуск |
|---|---|
| [fastapi_basics](examples/fastapi_basics) | `uv run --no-project --with fastapi --with httpx --with python-multipart --with pytest pytest -q` |
| [django_drf_ninja](examples/django_drf_ninja) | `uv run --no-project --with "django==5.2.*" --with djangorestframework --with django-ninja --with pytest pytest -q` |
| [django_polls](examples/django_polls) | `uv run --no-project --with "django==5.2.*" --with pytest --with pytest-django pytest -q` |
| [go_huma](examples/go_huma) | `go test ./...` |
| [rust_axum](examples/rust_axum) | `cargo test` |

## Связанное

- [Безопасность API](../../security/appsec/README.md): IDOR, mass assignment, SSRF, JWT
- [Авторизация](../../architecture/auth/README.md): Keycloak, RBAC, паттерны для браузера
- [Frontend](../frontend/README.md): FSD, TanStack, Orval
