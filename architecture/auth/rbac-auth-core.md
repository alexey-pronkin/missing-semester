# Общая библиотека авторизации: JWT + Casbin + локальные роли

Код рабочий и покрыт тестами: [examples/auth_core](examples/auth_core) (PyJWT 2.15, pycasbin, FastAPI 0.165, Ninja 1.8).

## Задача

- Несколько сервисов: часть на **FastAPI**, часть на **Django Ninja**.
- Пользователи приходят из **Keycloak** (JWT), часть ролей — в токене.
- Часть прав лежит в **локальной БД** сервиса: «редактор проекта №5», «согласующий в org:acme».
- Самописная авторизация разрослась: каждый сервис по-своему парсит заголовок, кеширует ключи, проверяет роли.

Хочется: **одна библиотека**, тонкие адаптеры под фреймворки, декларативные правила.

## Почему не готовый «комбайн»

`fastapi-users`, `django-allauth`, DRF permissions и т.п. жёстко привязаны к своему фреймворку и ORM
(`fastapi-users` — к FastAPI + SQLAlchemy/Beanie). Переиспользовать в Django Ninja не выйдет.

А протокол OIDC/JWT и матрица прав — это **чистый Python**. Их можно вынести в пакет без
зависимостей от фреймворка, а к фреймворку приделать адаптер на 20 строк.

Это идея **портов и адаптеров** (hexagonal):
ядро объявляет интерфейс (`LocalPermissionProvider`), сервис подставляет реализацию на своей ORM.
См. [организацию кода](../../web/backend/05-project-structure.md).

## Устройство

```text
auth_core/
├── models.py        # UserContext — единый пользователь для всех фреймворков
├── security.py      # KeycloakValidator — JWT -> UserContext
├── permissions.py   # LocalPermissionProvider (порт) + PermissionChecker (Casbin)
├── model.conf       # модель доступа Casbin
└── policy.csv       # правила
adapters/
├── fastapi_auth.py  # Depends(current_user), Depends(require(...))
└── ninja_auth.py    # HttpBearer + ensure_can(...)
```

```mermaid
flowchart TD
    R[HTTP-запрос<br/>Authorization: Bearer JWT] --> A{Адаптер<br/>FastAPI Depends / Ninja HttpBearer}
    A --> V[KeycloakValidator<br/>подпись по JWKS, RS256, iss, aud, exp]
    V -- TokenError --> E401[401]
    V --> U[UserContext<br/>sub, jwt_roles]
    U --> C[PermissionChecker.can<br/>user, domain, obj, act]
    C --> P[LocalPermissionProvider<br/>роли из БД сервиса для домена]
    P -. кеш Redis 1-5 мин .-> P
    C --> CB[Casbin enforcer<br/>model.conf + policy.csv]
    CB -- deny --> E403[403]
    CB -- allow --> H[Хендлер / сервис]
```

### 1. `UserContext` — один пользователь на всех

```python
class UserContext(BaseModel):
    sub: str
    username: str = ""
    email: str | None = None
    jwt_roles: set[str] = Field(default_factory=set)              # из Keycloak, глобальные
    local_roles: dict[str, set[str]] = Field(default_factory=dict) # из БД, по доменам

    def roles_in(self, domain: str) -> set[str]:
        return self.jwt_roles | self.local_roles.get(domain, set())
```

Откуда бы ни пришёл пользователь — Keycloak OIDC, Kerberos через Keycloak, сервисный токен — на выходе один `UserContext`.

### 2. `KeycloakValidator` — проверка токена

```python
validator = KeycloakValidator(
    issuer="https://kc.example.com/realms/acme",
    audience="billing-api",          # client_id API; в Keycloak нужен Audience mapper
)
user = validator.validate(token)     # TokenError при любой проблеме
```

Внутри:

- `PyJWKClient` скачивает JWKS, кеширует набор ключей (5 минут по умолчанию) и сам перекачивает при ротации (новый `kid`, не чаще раза в 30 с);
- `algorithms=["RS256"]` — белый список, `alg` из заголовка токена не доверяем;
- проверяются `iss`, `aud`, `exp`, обязательные claims;
- роли собираются из `realm_access.roles` и `resource_access[client_id].roles`.

Тесты в `test_security.py` проверяют: чужой `aud`, чужой `iss`, протухший токен, `alg: none`,
подмену RS256 → HS256 с публичным ключом как HMAC-секретом. Все отклоняются.

### 3. Порт для локальных прав

```python
class LocalPermissionProvider(Protocol):
    def get_user_roles(self, user_sub: str, domain: str) -> set[str]: ...
```

Реализация в Django-сервисе:

```python
class DjangoRolesProvider:
    def get_user_roles(self, user_sub, domain):
        return set(
            UserRole.objects.filter(user_sub=user_sub, domain=domain)
            .values_list("role", flat=True)
        )
```

В FastAPI-сервисе — то же самое через `select(UserRole.role).where(...)` в SQLAlchemy.

### 4. Casbin: правила декларативно

`model.conf` — RBAC + иерархия ролей + домены:

```ini
[request_definition]
r = role, dom, obj, act

[policy_definition]
p = role, dom, obj, act

[role_definition]
g = _, _                      # g, editor, viewer => editor наследует права viewer

[policy_effect]
e = some(where (p.eft == allow))

[matchers]
m = g(r.role, p.role) && (p.dom == "*" || r.dom == p.dom) && keyMatch(r.obj, p.obj) && (p.act == "*" || r.act == p.act)
```

`policy.csv`:

```csv
p, viewer, *, invoices, read
p, editor, *, invoices, write
p, billing-approver, org:acme, invoices, approve
p, auditor, *, reports/*, read
p, admin, *, *, *
g, editor, viewer
```

Проверка:

```python
checker = PermissionChecker(provider=DjangoRolesProvider())
checker.can(user, "project:5", "invoices", "write")
# = any(enforce(role, "project:5", "invoices", "write") for role in jwt_roles | local_roles["project:5"])
```

Как это работает:

- **глобальные роли** из JWT действуют во всех доменах;
- **локальные роли** подгружаются из БД только для запрошенного домена (и кешируются в `UserContext` на время запроса);
- `editor` в `project:5` может `write` и `read` (наследует `viewer`), но в `project:6` — ничего;
- `keyMatch` даёт шаблоны объектов: `reports/*`.

Пользователей в Casbin мы **не** складываем (`g, alice, editor, project:5`) — роли считаются на лету из токена и БД.
Так enforcer остаётся неизменяемым и потокобезопасным, а источник правды по членству один — БД сервиса.

### 5. Адаптеры

**FastAPI:**

```python
current_user, require = build_auth(validator, checker)

@app.post("/projects/{project_id}/invoices")
def create_invoice(project_id: int,
                   user: Annotated[UserContext, Depends(require("invoices", "write"))]):
    ...
```

**Django Ninja:**

```python
api = NinjaAPI(auth=KeycloakNinjaAuth(validator))

@api.post("/projects/{project_id}/invoices")
def create_invoice(request, project_id: int):
    ensure_can(checker, request, f"project:{project_id}", "invoices", "write")  # HttpError(403)
    ...
```

Правила (`model.conf`, `policy.csv`) при переносе ручки из FastAPI в Ninja не меняются вообще.

## Кеш локальных ролей в Redis

Ходить в БД за ролями на каждый запрос дорого. Обёртка над провайдером:

```python
import json
from redis import Redis

class CachedRolesProvider:
    def __init__(self, inner: LocalPermissionProvider, redis: Redis, ttl: int = 120):
        self.inner, self.redis, self.ttl = inner, redis, ttl

    def get_user_roles(self, user_sub: str, domain: str) -> set[str]:
        key = f"roles:{user_sub}:{domain}"
        if (cached := self.redis.get(key)) is not None:
            return set(json.loads(cached))
        roles = self.inner.get_user_roles(user_sub, domain)
        self.redis.set(key, json.dumps(sorted(roles)), ex=self.ttl)
        return roles

    def invalidate(self, user_sub: str, domain: str) -> None:
        self.redis.delete(f"roles:{user_sub}:{domain}")   # вызвать при изменении ролей
```

TTL — компромисс: чем больше, тем дольше живут отозванные права. Для критичных действий
(удаление, платежи) — инвалидация при изменении ролей или чтение мимо кеша.

## Альтернативы

| Подход | Когда подходит | Минусы |
|---|---|---|
| Множества ролей (`user.roles & {"admin"}`) | Ролей мало, все в токене, нет доменов | Не масштабируется, логика размазана по `if` |
| **pycasbin** (этот пример) | RBAC с доменами и иерархией, ABAC-условия, одинаково в Python / Go / Rust | Свой DSL, сложные ABAC-матчеры трудно отлаживать |
| **Oso** | Правила на языке Polar рядом с кодом, фильтрация списков (data filtering) | Открытая библиотека объявлена устаревшей (декабрь 2023), развивается облачный Oso Cloud |
| **Cerbos** | Отдельный PDP-сервис, политики в YAML, аудит, тестирование политик | Ещё один сервис, сетевой вызов |
| **OpenFGA / SpiceDB** (ReBAC, Zanzibar) | Права через связи: папки, команды, шаринг документов, миллионы объектов | Нужно синхронизировать связи в отдельное хранилище |
| **OPA (Rego)** | Единые политики для инфраструктуры и API (Kubernetes, Envoy) | Rego непривычен, для бизнес-прав тяжеловат |
| **Keycloak Authorization Services / UMA** | Всё уже в Keycloak, права на ресурсы через policy enforcer | Сложная настройка, права живут в IdP, а не рядом с данными |

Правило выбора: пока права выражаются через «роль × домен × действие» — Casbin.
Когда главное — «кто чем владеет и с кем поделился» — смотреть в сторону ReBAC (OpenFGA, SpiceDB).

## Защита на уровне объекта

Проверка роли не спасает от [IDOR](../../security/appsec/idor.md): «редактор проекта» не должен видеть
счета другого проекта. Домен (`project:5`) нужно брать из **самого объекта** в БД, а не из URL,
если объект может быть перемещён или URL подделан:

```python
invoice = get_object_or_404(Invoice, id=invoice_id)
ensure_can(checker, request, f"project:{invoice.project_id}", "invoices", "read")
```

## Источники

- [Casbin — Supported models (RBAC with domains)](https://casbin.org/docs/rbac-with-domains)
- [pycasbin](https://github.com/casbin/pycasbin)
- [PyJWT — PyJWKClient](https://pyjwt.readthedocs.io/en/stable/api.html#jwt.PyJWKClient)
- [Keycloak — Audience support](https://www.keycloak.org/docs/latest/server_admin/#audience-support)
- [OpenFGA](https://openfga.dev/), [SpiceDB](https://authzed.com/spicedb), [Cerbos](https://www.cerbos.dev/), [OPA](https://www.openpolicyagent.org/)
- [Oso (open source, deprecated)](https://github.com/osohq/oso)
