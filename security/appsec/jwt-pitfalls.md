# Ловушки валидации JWT (Keycloak и не только)

Атаки проверены тестами в
[auth_core/test_security.py](../../architecture/auth/examples/auth_core/test_security.py) (PyJWT 2.15).

JWT = `base64url(header).base64url(payload).signature`. Подпись гарантирует **целостность**, но не **секретность**:
payload может прочитать кто угодно.

## Правильная проверка (PyJWT)

```python
payload = jwt.decode(
    token,
    signing_key,                         # из JWKS по kid, см. ниже
    algorithms=["RS256"],                # белый список, НЕ из заголовка токена
    audience="billing-api",              # кому выдан токен
    issuer="https://kc.example.com/realms/acme",
    leeway=10,                           # секунды на рассинхрон часов
    options={"require": ["exp", "iat", "sub", "iss", "aud"]},
)
```

Готовый класс: [KeycloakValidator](../../architecture/auth/examples/auth_core/auth_core/security.py).

## Ловушки

| Ошибка | Чем грозит | Как правильно |
|---|---|---|
| Не проверяется `aud` | Токен сервиса «Почта» подходит к «Бухгалтерии» (один Keycloak на всех) | `audience=<client_id API>`; в Keycloak нужен **Audience mapper**, иначе в `aud` часто только `account` |
| Не проверяется `iss` | Подходят токены из другого realm или стенда (dev-токен на проде) | `issuer=` точный URL realm |
| `alg` берётся из заголовка токена | **`alg: none`**: токен без подписи принимается | `algorithms=["RS256"]` явно |
| То же | **Key confusion**: атакующий подписывает HS256, используя **публичный** RSA-ключ как HMAC-секрет | Белый список только асимметричных алгоритмов; ключ привязан к алгоритму |
| `options={"verify_signature": False}` (PyJWT) или `jwt.get_unverified_claims` (python-jose) в проде | Токен можно подделать целиком | Без подписи читать только заголовок (`jwt.get_unverified_header` → `kid`) |
| Нет `exp` или он большой | Украденный токен живёт сутками | `require: ["exp"]`, access token на 5–15 минут |
| Секреты в payload | Payload всего лишь base64: виден в логах, браузере, прокси | Только идентификаторы и роли; секреты никогда |
| Ключ RSA зашит в код | Ротация ключей в Keycloak ломает прод | JWKS + кеш по `kid` |
| Роли только из токена | Права меняются только после истечения токена | Критичные права дополнительно проверять в БД (см. [auth_core](../../architecture/auth/rbac-auth-core.md)) |

Тесты, которые воспроизводят атаки (все отклоняются, `TokenError`):

- `test_rejects_bad_claims[wrong-aud | wrong-iss | expired]`;
- `test_rejects_alg_none`: токен с `{"alg": "none"}` и пустой подписью;
- `test_rejects_hs256_key_confusion`: HMAC-SHA256 подпись, где секрет равен PEM публичного ключа.

## JWKS и ротация ключей

Keycloak публикует ключи на `{issuer}/protocol/openid-connect/certs`. У токена в заголовке есть `kid`, по нему выбирается ключ.

```python
from jwt import PyJWKClient

jwks = PyJWKClient(f"{issuer}/protocol/openid-connect/certs", cache_keys=True)
key = jwks.get_signing_key_from_jwt(token).key   # кеш; при неизвестном kid перекачает JWKS
```

- Не ходить за JWKS на каждый запрос: кеш с TTL. В `PyJWKClient` набор ключей кешируется по умолчанию
  (`cache_jwk_set=True`, `lifespan=300` с), `cache_keys=True` добавляет LRU-кеш ключей по `kid`.
- Неизвестный `kid` перекачивает JWKS, но с ограничением частоты (иначе мусорные `kid` устроят DoS Keycloak).
  В PyJWT 2.15 это встроено: принудительное обновление не чаще раза в `cooldown_duration=30` с.
- `jku` и `x5u` из заголовка токена **игнорировать**: URL ключей задаётся конфигом, а не токеном.

## Отзыв токенов (revocation)

JWT валиден до `exp`, даже если пользователя уволили и заблокировали в Keycloak 2 минуты назад.

| Способ | Цена |
|---|---|
| Короткий access token (5–15 мин) + refresh token | Почти бесплатно; окно до 15 минут остаётся |
| Denylist в Redis по `jti` (или `sub` + время) с TTL = остаток `exp` | Один `GET` в Redis на запрос |
| Token introspection (`/protocol/openid-connect/token/introspect`, RFC 7662) | Запрос в Keycloak на каждый вызов (можно кешировать на секунды); точный статус |
| Критичные действия перепроверять в локальной БД (активен ли пользователь, есть ли роль) | Запрос в БД, только на опасных ручках |
| BFF: токены на сервере, logout удаляет сессию | Нужен Redis, см. [паттерны](../../architecture/auth/browser-auth-patterns.md) |

```python
# denylist по jti
def is_revoked(payload) -> bool:
    return redis.exists(f"revoked:{payload['jti']}") == 1

def revoke(payload) -> None:
    ttl = max(1, payload["exp"] - int(time.time()))
    redis.set(f"revoked:{payload['jti']}", 1, ex=ttl)
```

## Хранение в браузере

`localStorage` доступен любому JS на странице, поэтому XSS означает кражу токена. Варианты (память JS, HttpOnly-cookie, BFF)
и их сравнение описаны в [паттернах авторизации в браузере](../../architecture/auth/browser-auth-patterns.md).

## Источники

- [RFC 7519: JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 8725: JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [PyJWT docs](https://pyjwt.readthedocs.io/), [PyJWKClient](https://pyjwt.readthedocs.io/en/stable/api.html#jwt.PyJWKClient)
- [OWASP JWT Cheat Sheet (примеры на Java, принципы общие)](https://cheatsheetseries.owasp.org/cheatsheets/JSON_Web_Token_for_Java_Cheat_Sheet.html)
- [RFC 7662: Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
