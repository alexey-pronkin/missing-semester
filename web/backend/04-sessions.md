# Сессии: память процесса или Redis

Где хранить серверную сессию и как настроить её в Django и FastAPI. Проверял на Django 5.2 и Starlette 1.x.

## Как работает сессия

1. Пользователь логинится → сервер генерирует случайный `session_id`.
2. Данные (`user_id`, токены, корзина...) кладутся в хранилище по ключу `session_id`.
3. Клиенту уходит только `session_id`:
   `Set-Cookie: sessionid=...; HttpOnly; Secure; SameSite=Lax; Path=/`.
4. Браузер шлёт cookie с каждым запросом → сервер достаёт данные из хранилища.

Флаги cookie:

- `HttpOnly` — JS не видит cookie (защита от кражи через XSS).
- `Secure` — только по HTTPS.
- `SameSite=Lax/Strict` — cookie не уходит с чужих сайтов при POST (основная защита от CSRF).

## Где хранить

| Хранилище | Плюсы | Минусы |
|---|---|---|
| Память процесса (dict) | Быстро, ноль инфраструктуры | Рестарт = все разлогинены; у каждого воркера **своя** память — при 4 воркерах gunicorn/uvicorn сессия «то есть, то нет» |
| Подписанная cookie | Без хранилища | Лимит ~4 КБ на cookie (минимум, который браузер обязан поддержать по RFC 6265), **нельзя отозвать** на сервере, данные видны клиенту (подписаны, но не зашифрованы) |
| БД (PostgreSQL) | Надёжно | Запрос в БД на каждый HTTP-запрос, нужна чистка протухших |
| **Redis** | Общая для всех воркеров и реплик, переживает деплой, TTL из коробки, мгновенный logout (`DEL`) | Ещё один сервис, нужна отказоустойчивость |

**Итог:** память — только для локальной разработки, в проде — Redis (или БД, если Redis нет).

## Django

Сессии встроены: `SessionMiddleware`, `request.session` — dict-подобный объект.
По умолчанию хранятся в БД (`django.contrib.sessions.backends.db`).
Значения по умолчанию: `SESSION_COOKIE_HTTPONLY=True`, `SESSION_COOKIE_SAMESITE="Lax"`, `SESSION_COOKIE_AGE` = 2 недели,
а `SESSION_COOKIE_SECURE=False` — его в проде включаю явно.

С Django 4.0 Redis-кеш встроен — `django-redis` не обязателен:

```python
# settings.py
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": "redis://redis:6379/1",
    }
}
SESSION_ENGINE = "django.contrib.sessions.backends.cache"   # только Redis
# SESSION_ENGINE = "django.contrib.sessions.backends.cached_db"  # Redis + запись в БД (надёжнее)
SESSION_CACHE_ALIAS = "default"

SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SECURE = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_AGE = 60 * 60 * 8
```

```python
# в любом view или хендлере Django Ninja
request.session["cart"] = [1, 2, 3]
request.session.cycle_key()   # сменить id после логина (защита от session fixation)
request.session.flush()       # logout
```

## FastAPI

Из коробки только `starlette.middleware.sessions.SessionMiddleware` — это **подписанная cookie**
(itsdangerous): данные лежат у клиента, их можно прочитать (base64), нельзя подделать, нельзя отозвать.

Для сессий в Redis:

- библиотека `starsessions` (`SessionMiddleware` + `RedisStore`);
- или свой тонкий middleware на `redis.asyncio`:

```python
import json, secrets
from redis.asyncio import Redis
from starlette.middleware.base import BaseHTTPMiddleware

redis = Redis.from_url("redis://redis:6379/0")
TTL = 8 * 3600

class RedisSessionMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        sid = request.cookies.get("sid")
        raw = await redis.get(f"sess:{sid}") if sid else None
        request.state.session = json.loads(raw) if raw else {}
        before = dict(request.state.session)

        response = await call_next(request)

        if request.state.session != before:
            sid = sid if raw else secrets.token_urlsafe(32)
            await redis.set(f"sess:{sid}", json.dumps(request.state.session), ex=TTL)
            response.set_cookie("sid", sid, httponly=True, secure=True, samesite="lax", max_age=TTL)
        return response
```

## А нужны ли сессии вообще?

- **SPA шлёт `Authorization: Bearer <JWT>`** → бэкенд stateless, сессии не нужны.
- **BFF** (токены Keycloak лежат на сервере, браузер знает только HttpOnly-cookie) → сессии в Redis нужны.

Подробное сравнение: [паттерны авторизации в браузере](../../architecture/auth/browser-auth-patterns.md).

## Источники

- [Django — How to use sessions](https://docs.djangoproject.com/en/5.2/topics/http/sessions/)
- [Django — Redis cache backend (с 4.0)](https://docs.djangoproject.com/en/5.2/topics/cache/#redis)
- [Starlette — SessionMiddleware](https://starlette.dev/middleware/#sessionmiddleware)
- [starsessions](https://github.com/alex-oleshkevich/starsessions)
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [RFC 6265 — HTTP State Management (cookies)](https://www.rfc-editor.org/rfc/rfc6265#section-6.1)
