# Аутентификация и авторизация

Partially AI generated. Нашёл ошибку — issue / PR.

## Заметки

| Файл | О чём |
|---|---|
| [keycloak-kerberos.md](keycloak-kerberos.md) | Keycloak как IdP для Django / FastAPI, роли в токене, Kerberos и keytab |
| [rbac-auth-core.md](rbac-auth-core.md) | Общая библиотека авторизации для FastAPI и Django Ninja: JWT + Casbin + локальные роли |
| [browser-auth-patterns.md](browser-auth-patterns.md) | SPA + JWT, BFF, split token, API Gateway: где хранить токены в браузере |
| [examples/auth_core](examples/auth_core) | Рабочий пакет с тестами (JWT-ловушки, RBAC с доменами, адаптеры) |

Смежное: [сессии](../../web/backend/04-sessions.md), [ловушки JWT](../../security/appsec/jwt-pitfalls.md),
[IDOR](../../security/appsec/idor.md).

## Словарь

| Термин | Коротко |
|---|---|
| **Аутентификация (authN)** | *Кто ты?* Проверка личности: пароль, SSO, Kerberos-тикет, сертификат. Ошибка → **401** |
| **Авторизация (authZ)** | *Что тебе можно?* Проверка прав на действие / объект. Ошибка → **403** (или 404, чтобы скрыть объект) |
| **OAuth 2.0** | Протокол **делегирования доступа**: клиент получает access token на ресурс. Сам по себе не говорит, *кто* пользователь |
| **OIDC (OpenID Connect)** | Надстройка над OAuth 2.0 для **аутентификации**: добавляет `id_token` (JWT о пользователе), `userinfo`, discovery (`/.well-known/openid-configuration`) |
| **Authorization Code + PKCE** | Стандартный поток для браузера и мобилок: редирект на IdP → `code` → обмен на токены. PKCE (`code_verifier` / `code_challenge`) защищает от перехвата `code`. Implicit flow устарел |
| **Access token** | Короткоживущий (минуты) пропуск к API, обычно JWT |
| **Refresh token** | Долгоживущий, нужен только чтобы получить новый access token. Хранить особенно бережно |
| **JWT** | `header.payload.signature` в base64url. Подписан, но **не зашифрован**: payload читает любой |
| **JWKS** | JSON с публичными ключами IdP (`kid` → ключ). По нему сервис проверяет подпись JWT без обращения к IdP |
| **Introspection** | Спросить у IdP «жив ли токен?» (RFC 7662). Медленнее, но видит отзыв |
| **RBAC** | Права через роли: `admin`, `editor`. Просто, но роли разрастаются |
| **ABAC** | Права через атрибуты: `user.department == doc.department and time < 18:00` |
| **ReBAC** | Права через связи в графе: «редактор папки → редактор всех документов в ней» (Google Zanzibar, OpenFGA, SpiceDB) |
| **Kerberos** | Протокол SSO в корпоративной сети (Active Directory): пользователь логинится в Windows, сервисы получают тикеты без пароля |
| **SPNEGO** | Как Kerberos-тикет передаётся по HTTP: `Authorization: Negotiate <base64>` |
| **Keytab** | Файл с ключами сервисного принципала (`HTTP/host@REALM`). Позволяет сервису расшифровывать тикеты без ввода пароля. Это **секрет** |
| **IdP** | Identity Provider: Keycloak, Azure AD / Entra ID, Okta, ADFS |
