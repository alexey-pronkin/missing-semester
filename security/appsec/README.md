# AppSec для backend: шпаргалка

Уязвимости, которые чаще всего встречаются в API на FastAPI / Django Ninja / DRF, и как проверить свой проект.
Ориентир — [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/).
Полный список 2023: API1 BOLA, API2 Broken Authentication, API3 BOPLA, API4 Unrestricted Resource Consumption,
API5 Broken Function Level Authorization, API6 Unrestricted Access to Sensitive Business Flows, API7 SSRF,
API8 Security Misconfiguration, API9 Improper Inventory Management, API10 Unsafe Consumption of APIs.

## Заметки

| Тема | OWASP API 2023 | Суть в одну строку |
|---|---|---|
| [IDOR / BOLA](idor.md) | API1 | Подставил чужой `id` и получил чужой объект |
| [Mass Assignment / BOPLA](mass-assignment.md) | API3 | Прислал `"is_admin": true` и стал админом, или ответ отдал лишние поля |
| [SSRF](ssrf.md) | API7 | Сервер сходил по URL пользователя во внутреннюю сеть |
| [Ловушки JWT](jwt-pitfalls.md) | API2 | Не проверили `aud`/`iss`/`alg`, токен нельзя отозвать |
| [N+1 и лимиты](../../web/backend/06-orm-n-plus-1.md) | API4 | Один запрос с `?limit=100000` кладёт базу |

Связанное:

- [Ролевая модель и auth_core (Keycloak + Casbin)](../../architecture/auth/rbac-auth-core.md)
- [Паттерны авторизации в браузере (SPA, BFF...)](../../architecture/auth/browser-auth-patterns.md)
- Тесты на IDOR, роли, `extra="forbid"`: [fastapi_basics](../../web/backend/examples/fastapi_basics)
- Тесты на `alg=none`, подмену HS256/RS256, `aud`/`iss`: [auth_core/test_security.py](../../architecture/auth/examples/auth_core/test_security.py)
- Рабочий SSRF-фильтр с тестами: [examples/ssrf_guard.py](examples/ssrf_guard.py)

## Чеклист аудита своего проекта

| Что проверить | На что смотреть в коде | Хорошо |
|---|---|---|
| Схемы входа и выхода | Одна схема на вход и выход? `fields="__all__"`? | Отдельные `XxxIn` / `XxxPatch` / `XxxOut`, `extra="forbid"` на входе |
| Доступ к объектам (IDOR) | `.get(id=...)` без владельца или организации | `.filter(id=..., owner=request.auth)`; доступ к чужому даёт 404 |
| Кто владелец | `user_id` / `org_id` берутся из тела запроса? | Только из проверенного токена (`request.auth.sub`) |
| JWT | `jwt.decode` без `algorithms=`, `audience=`, `issuer=` | `algorithms=["RS256"]`, `aud` и `iss` обязательны, короткий `exp` |
| Права | `if user.is_admin` разбросаны по коду | Одна точка проверки (Casbin / сервисный слой), права на уровне объекта |
| Пагинация | Нет верхней границы `limit` | `limit: int = Query(20, le=100)`, единый формат пагинации |
| Размер запросов | Можно загрузить файл на 5 ГБ | `client_max_body_size` в nginx, `DATA_UPLOAD_MAX_MEMORY_SIZE` в Django, проверка размера в хендлере |
| N+1 | Сериализация в цикле обращается к FK | `select_related` / `prefetch_related`, тест на число запросов |
| SSRF | `requests.get(user_url)` | Allowlist, проверка резолвленного IP, без редиректов |
| Rate limiting | Логин, сброс пароля, дорогие отчёты без лимитов | Лимиты в nginx или gateway, `django-ratelimit`, `slowapi` (FastAPI) |
| CSRF | Auth на cookie без `SameSite` и CSRF-токена | `SameSite=Lax/Strict` + CSRF-токен (Django: `CsrfViewMiddleware`; Ninja: cookie-auth `django_auth`/`APIKeyCookie` проверяет CSRF сам, параметра `NinjaAPI(csrf=...)` в 1.x нет) |
| CORS | `allow_origins=["*"]` вместе с `allow_credentials=True` | Явный список origin-ов |
| Секреты | Ключи в git, в `settings.py`, в логах | Переменные окружения / Vault, `.env` в `.gitignore`, маскирование в логах |
| Ошибки | `DEBUG=True` на проде, stacktrace в ответе | `DEBUG=False`, единый `ErrorOut`, детали только в логах |
| Docs | `/docs` и `/openapi.json` открыты наружу | Закрыты или спрятаны за авторизацией |
| Зависимости | Старые версии с CVE | Dependabot, `pip-audit`, `npm audit` в CI |

## Как тестировать

- На каждую ручку с `{id}` писать тест «пользователь A не видит объект пользователя B» (см. [idor.md](idor.md#тест)).
- На каждую входную схему писать тест «лишнее поле даёт 422», если используется `extra="forbid"`.
- Проверять ручки с JWT: без токена, с токеном другого `aud`, с протухшим токеном.
- Руками: Burp Suite или Caido, либо `curl`, меняя `id`, тело и заголовки.

## Источники

- [OWASP API Security Top 10 — 2023](https://owasp.org/API-Security/editions/2023/en/0x11-t10/)
- [OWASP Cheat Sheet Series](https://cheatsheetseries.owasp.org/)
- [Django Ninja — CSRF](https://django-ninja.dev/guide/csrf/)
- [pip-audit](https://github.com/pypa/pip-audit)
