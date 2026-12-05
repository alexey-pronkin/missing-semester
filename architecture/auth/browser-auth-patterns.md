# Авторизация в браузере: SPA + JWT, BFF, Split Token, API Gateway

Стек для примеров: React (SPA) + Keycloak + Python-бэкенд (FastAPI / Django Ninja).
Главный вопрос — **где живут токены** и что украдёт злоумышленник при XSS.

Эти паттерны описаны в [RFC 10017 «OAuth 2.0 for Browser-Based Applications»](https://www.rfc-editor.org/rfc/rfc10017)
(BCP 212, август 2026; до публикации — черновик `draft-ietf-oauth-browser-based-apps`, последняя версия -27):
*Backend For Frontend*, *Token-Mediating Backend*, *Browser-based OAuth Client*.
Implicit grant, Password grant и OAuth-flow в Service Worker RFC прямо не рекомендует.

## 1. SPA + Direct JWT (браузер — OAuth-клиент)

React сам проходит Authorization Code + PKCE в Keycloak (`oidc-client-ts`, `react-oidc-context`, `keycloak-js`),
держит токены и шлёт `Authorization: Bearer <access_token>`.

```mermaid
sequenceDiagram
    participant U as Браузер (React)
    participant KC as Keycloak
    participant API as API (FastAPI / Ninja)
    U->>U: code_verifier, code_challenge = SHA256(verifier)
    U->>KC: /auth?response_type=code&code_challenge=...
    KC-->>U: redirect /callback?code=...
    U->>KC: POST /token code + code_verifier
    KC-->>U: access_token, refresh_token
    U->>API: GET /invoices Authorization: Bearer access_token
    API->>API: проверить подпись (JWKS), iss, aud, exp
    API-->>U: 200 JSON
```

- **Плюсы:** бэкенд stateless, Redis не нужен, нет CSRF (браузер сам не прикладывает `Authorization`).
- **Минусы:** XSS (зависимость из npm, `dangerouslySetInnerHTML`) читает токены из памяти или `localStorage`
  и отправляет злоумышленнику. Даже если токен только в памяти — вредоносный JS может сам вызвать API или запустить новый flow.
- RFC 10017 (§6.3) не рекомендует этот вариант для бизнес-приложений, чувствительных данных и персональных данных.
- Хранение: в памяти безопаснее `localStorage`, но F5 стирает токен → silent refresh (iframe с `prompt=none` ломается
  из-за блокировки third-party cookies) или refresh token с ротацией.

## 2. BFF (Backend for Frontend) + сессии в Redis

React **не видит токенов**. OAuth-клиент — это бэкенд (Django / FastAPI или отдельный прокси).
Браузеру достаётся только HttpOnly-cookie с `session_id`.

```mermaid
sequenceDiagram
    participant U as Браузер (React)
    participant BFF as BFF (Django / FastAPI)
    participant R as Redis
    participant KC as Keycloak
    participant API as API
    U->>BFF: GET /auth/login
    BFF-->>U: redirect в Keycloak (state, PKCE)
    U->>KC: логин (пароль / Kerberos)
    KC-->>U: redirect /auth/callback?code=...
    U->>BFF: GET /auth/callback?code=...
    BFF->>KC: POST /token (confidential client + secret)
    KC-->>BFF: access, refresh, id_token
    BFF->>R: SET sess:abc {tokens} EX ttl
    BFF-->>U: Set-Cookie: sid=abc; HttpOnly; Secure; SameSite=Lax
    U->>BFF: GET /api/invoices (cookie sid, X-CSRF-Token)
    BFF->>R: GET sess:abc
    BFF->>BFF: access протух? -> refresh в Keycloak
    BFF->>API: GET /invoices Bearer access_token
    API-->>BFF: 200
    BFF-->>U: 200
```

- **Плюсы:** JS физически не может прочитать токены; confidential client (с секретом) сильнее public client;
  мгновенный logout (`DEL` в Redis); меньше трафика (JWT с кучей ролей не гоняется из браузера); нет CORS, если BFF на том же домене.
- **Минусы:** stateful — нужен отказоустойчивый Redis; нужна защита от CSRF; BFF — ещё одна точка отказа.
- XSS всё ещё опасен (скрипт может делать запросы от имени пользователя, пока открыта вкладка), но **украсть** токены и
  пользоваться ими с другой машины нельзя.

Готовые решения: `oauth2-proxy`, Duende BFF (.NET), в Python — свой слой на `authlib` / `mozilla-django-oidc` +
сессии в Redis ([сессии](../../web/backend/04-sessions.md)).

## 3. Token-Mediating Backend / Split Token

Компромисс: бэкенд получает токены, refresh token прячет в HttpOnly-cookie, а **короткий** access token
отдаёт в JSON — React держит его в памяти и шлёт как Bearer.

```text
POST /auth/callback  -> Set-Cookie: rt=<refresh>; HttpOnly; Secure; SameSite=Strict; Path=/auth/refresh
                        { "access_token": "...", "expires_in": 300 }
POST /auth/refresh   -> браузер сам приложит cookie rt -> новый access_token в JSON
GET  /api/...        -> Authorization: Bearer <access из памяти>
```

- **Плюсы:** API stateless (Redis не нужен), F5 не разлогинивает, refresh недоступен JS,
  CSRF не страшен для API (Bearer); `/auth/refresh` защищают `SameSite=Strict` + узкий `Path` + проверка `Origin`.
- **Минусы:** access token всё равно в JS (пусть живёт 1–5 минут); нужно писать свои `/callback` и `/refresh`.
- Вариант «split token»: подпись JWT в HttpOnly-cookie, header+payload — в JS; шлюз склеивает. Встречается реже.

## 4. API Gateway Auth

Перед сервисами стоит шлюз, который делает работу BFF централизованно:
Nginx / Traefik / Envoy + `oauth2-proxy` (forward auth / `auth_request` / `ext_authz`), Kong, APISIX.

```text
Браузер --cookie--> Gateway --(проверил сессию в Redis / Keycloak)--> сервисы
                              пробрасывает: Authorization: Bearer <JWT>
                              или X-User-Id, X-User-Roles (только во внутренней сети!)
```

```nginx
location /api/ {
    auth_request /oauth2/auth;                        # oauth2-proxy проверяет cookie
    auth_request_set $token $upstream_http_authorization;
    proxy_set_header Authorization $token;            # сервису — готовый JWT
    proxy_pass http://backend;
}
location = /oauth2/auth {
    internal;
    proxy_pass http://oauth2-proxy:4180;
}
```

- **Плюсы:** сервисы на FastAPI / Ninja вообще не думают о логине, редиректах и refresh; единые правила для десятков сервисов.
- **Минусы:** самая сложная инфраструктура, трудно отлаживать локально.
- Сервисам лучше всё равно проверять JWT (zero trust), а не слепо верить заголовкам `X-User-*`:
  достаточно одной дыры в сети, чтобы их подделали.

## Сравнение

| | 1. SPA + JWT | 2. BFF + Redis | 3. Split / Token-Mediating | 4. API Gateway |
|---|---|---|---|---|
| Где access token | Память JS / storage | Redis на сервере | Память JS (коротко) | Шлюз / Redis |
| Где refresh token | JS | Redis | HttpOnly-cookie | Шлюз / Redis |
| Кража токенов через XSS | Да | Нет | Только короткий access | Нет |
| CSRF | Не актуален | Нужна защита | Только для `/refresh` | Нужна защита |
| Redis / состояние | Нет | Да | Нет | Да |
| OAuth-клиент | Public (без секрета) | Confidential | Confidential | Confidential |
| Сложность | Низкая | Средняя | Средняя | Высокая |

## Защита от CSRF при cookie-аутентификации

CSRF — чужой сайт заставляет браузер отправить запрос на ваш домен, и браузер **сам приложит cookie**.

1. **`SameSite=Lax`** (или `Strict`) — cookie не уходит в кросс-сайтовых POST / fetch. Основная защита, но не единственная:
   поддомены считаются same-site, `Lax` пропускает GET-навигацию (поэтому GET не должен менять состояние).
2. **CSRF-токен** (double submit): сервер кладёт случайный токен в cookie, читаемую JS (`csrftoken`), фронт дублирует его
   в заголовке `X-CSRFToken`, сервер сравнивает. Так работает встроенный `CsrfViewMiddleware` в Django.
   В Ninja 1.x CSRF включается сам для cookie-аутентификации (`django_auth`, `APIKeyCookie(csrf=True)` по умолчанию);
   параметра `NinjaAPI(csrf=True)` из 0.x больше нет — проверил на Ninja 1.8, он даёт `TypeError`.
3. **Кастомный заголовок** (`X-Requested-With: XMLHttpRequest`): кросс-доменный запрос с нестандартным заголовком требует
   CORS preflight, который чужой сайт не пройдёт при строгом CORS.
4. **Проверка `Origin` / `Sec-Fetch-Site`** на мутирующих запросах.
5. Строгий CORS: никаких `Access-Control-Allow-Origin: *` вместе с `Allow-Credentials`.

## Что выбрать

- **BFF + Redis** — корпоративные системы, SSO через Keycloak (в том числе Kerberos), требования безопасности к XSS,
  Django со встроенными сессиями. Для бизнес-приложений, чувствительных и персональных данных RFC 10017 «настоятельно рекомендует» именно BFF.
- **SPA + JWT (PKCE, токен в памяти)** — небольшой проект, публичное API для многих клиентов, нужен быстрый старт.
- **Split token** — нужен stateless-бэкенд, но refresh token в JS держать не хочется.
- **API Gateway** — много сервисов, есть платформенная команда.

Независимо от выбора: короткий access token, ротация refresh token, строгая проверка `aud`/`iss`/`alg` —
см. [ловушки JWT](../../security/appsec/jwt-pitfalls.md).

## Источники

- [RFC 10017 — OAuth 2.0 for Browser-Based Applications](https://www.rfc-editor.org/rfc/rfc10017)
- [RFC 9700 — OAuth 2.0 Security BCP](https://www.rfc-editor.org/rfc/rfc9700)
- [OWASP CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)
- [Django — CSRF protection](https://docs.djangoproject.com/en/5.2/ref/csrf/)
- [oauth2-proxy](https://oauth2-proxy.github.io/oauth2-proxy/), [nginx `auth_request`](https://nginx.org/en/docs/http/ngx_http_auth_request_module.html)
