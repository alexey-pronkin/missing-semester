# Keycloak и Kerberos (keytab) для Django / FastAPI

## Keycloak как IdP

Keycloak — open-source Identity Provider: SSO, OIDC / OAuth 2.0 / SAML, федерация с LDAP / AD, роли, MFA.
Приложение не хранит пароли: оно доверяет токенам, которые подписал Keycloak.

### Эндпоинты OIDC

Всё строится от **issuer** — `https://kc.example.com/realms/<realm>`.

| Эндпоинт | URL (относительно issuer) | Зачем |
|---|---|---|
| Discovery | `/.well-known/openid-configuration` | JSON со всеми URL ниже — берите оттуда, а не хардкодьте |
| JWKS | `/protocol/openid-connect/certs` | Публичные ключи для проверки подписи JWT |
| Authorize | `/protocol/openid-connect/auth` | Куда редиректить браузер для логина |
| Token | `/protocol/openid-connect/token` | Обмен `code` → токены, refresh, client credentials |
| Userinfo | `/protocol/openid-connect/userinfo` | Профиль пользователя по access token |
| Introspect | `/protocol/openid-connect/token/introspect` | «Токен ещё жив?» (для confidential-клиентов) |
| Logout | `/protocol/openid-connect/logout` | Завершить SSO-сессию |

> Старые версии Keycloak (до 17, дистрибутив на WildFly) имели префикс `/auth`: `https://kc/auth/realms/<realm>`.
> С Keycloak 17 (февраль 2022, Quarkus) префикса нет; вернуть его можно опцией `--http-relative-path=/auth`.

### Что лежит в access token

```json
{
  "iss": "https://kc.example.com/realms/acme",
  "aud": ["billing-api", "account"],
  "sub": "8c1f...-uuid",
  "azp": "web-frontend",
  "exp": 1767225600,
  "preferred_username": "ivan",
  "email": "ivan@example.com",
  "realm_access": { "roles": ["user", "offline_access"] },
  "resource_access": {
    "billing-api": { "roles": ["invoice-approver"] },
    "account": { "roles": ["manage-account"] }
  }
}
```

- **Realm roles** (`realm_access.roles`) — глобальные для всего realm-а: `admin`, `user`.
- **Client roles** (`resource_access.<client_id>.roles`) — роли конкретного приложения. Лучше для прав
  сервиса: не засоряют общий список и не путаются между сервисами.
- `azp` — какой клиент запросил токен (фронтенд), `aud` — **кому** токен предназначен (ваш API).

### Ловушка с `aud`

По умолчанию Keycloak кладёт в `aud` часто только `account` (или вообще ничего полезного),
а не client_id вашего API. Если сервис проверяет `aud == "billing-api"` — валидация упадёт; если не проверяет —
токен от любого другого клиента realm-а подойдёт к вашему API.

Правильно: в Keycloak **Client scopes → dedicated scope клиента-фронтенда → Add mapper → Audience**,
Included Client Audience = `billing-api`. Тогда токены, выданные фронтенду, будут адресованы API,
а API строго проверяет `aud`. Подробнее — [ловушки JWT](../../security/appsec/jwt-pitfalls.md).

### Django: два способа подключить

**1. Сессии (классический серверный рендеринг или BFF)** — `mozilla-django-oidc`:

```python
# settings.py
INSTALLED_APPS += ["mozilla_django_oidc"]
AUTHENTICATION_BACKENDS = ["myapp.auth.KeycloakOIDCBackend"]

OIDC_RP_CLIENT_ID = "web-backend"
OIDC_RP_CLIENT_SECRET = env("OIDC_SECRET")
OIDC_RP_SIGN_ALGO = "RS256"
OIDC_OP_JWKS_ENDPOINT = f"{ISSUER}/protocol/openid-connect/certs"
OIDC_OP_AUTHORIZATION_ENDPOINT = f"{ISSUER}/protocol/openid-connect/auth"
OIDC_OP_TOKEN_ENDPOINT = f"{ISSUER}/protocol/openid-connect/token"
OIDC_OP_USER_ENDPOINT = f"{ISSUER}/protocol/openid-connect/userinfo"
OIDC_STORE_ACCESS_TOKEN = True   # если бэкенд сам ходит в другие API от имени пользователя

# urls.py
path("oidc/", include("mozilla_django_oidc.urls")),   # /oidc/authenticate/, /oidc/callback/
```

```python
# myapp/auth.py — роли из токена в группы Django
from mozilla_django_oidc.auth import OIDCAuthenticationBackend

class KeycloakOIDCBackend(OIDCAuthenticationBackend):
    def create_user(self, claims):
        user = super().create_user(claims)
        return self.update_user(user, claims)

    def update_user(self, user, claims):
        user.username = claims.get("preferred_username", user.username)
        user.is_staff = "admin" in claims.get("realm_access", {}).get("roles", [])
        user.save()
        return user
```

После логина работает обычный `request.user`, а в Django Ninja — `auth=django_auth`.

**2. Bearer-токен (SPA / другие сервисы ходят в API)** — проверяем JWT на каждом запросе:

```python
from ninja.security import HttpBearer
from auth_core import KeycloakValidator, TokenError

validator = KeycloakValidator(
    issuer="https://kc.example.com/realms/acme",
    audience="billing-api",
)

class KeycloakAuth(HttpBearer):
    def authenticate(self, request, token):
        try:
            return validator.validate(token)   # -> request.auth (UserContext)
        except TokenError:
            return None                        # -> 401
```

Полный вариант с ролями и Casbin — [rbac-auth-core.md](rbac-auth-core.md).
В FastAPI то же самое через `HTTPBearer` + `Depends`.

## Kerberos и keytab

### Зачем

В корпоративной сети пользователь уже вошёл в Windows-домен (Active Directory). Kerberos позволяет
открыть внутренний сайт **без ввода пароля**: браузер сам отправляет тикет в заголовке
`Authorization: Negotiate <SPNEGO-token>`.

```mermaid
sequenceDiagram
    participant B as Браузер (вошёл в домен)
    participant KDC as AD / KDC
    participant S as Сервис (HTTP/app.corp.local)
    B->>S: GET /
    S-->>B: 401 WWW-Authenticate: Negotiate
    B->>KDC: дай тикет для HTTP/app.corp.local
    KDC-->>B: service ticket (зашифрован ключом сервиса)
    B->>S: GET / Authorization: Negotiate <ticket>
    S->>S: расшифровать тикет ключом из keytab
    S-->>B: 200, пользователь ivan@CORP.LOCAL
```

### Что такое keytab

**Keytab** — файл с долговременными ключами Kerberos-принципала (обычно сервисного):
`HTTP/app.corp.local@CORP.LOCAL`. С ним сервис расшифровывает тикеты, не зная пароля в открытом виде.

- **Principal** — имя в Kerberos. Для веб-сервиса — **SPN** `HTTP/<FQDN>@REALM` (именно `HTTP`, даже для HTTPS).
- **KVNO** — номер версии ключа; меняется при смене пароля аккаунта → старый keytab перестаёт работать.
- **Enctype** — тип шифрования (`aes256-cts-hmac-sha1-96`, `aes128-...`, устаревший `rc4-hmac`).
- Keytab = пароль. Права `0600`, в Kubernetes — Secret, не в git.

### Как сделать keytab

**Active Directory** (на контроллере домена, от администратора):

```powershell
# 1. Сервисная учётка, например svc-app, пароль не истекает
# 2. Привязать SPN и выгрузить keytab
ktpass -princ HTTP/app.corp.local@CORP.LOCAL `
       -mapuser CORP\svc-app `
       -pass * `
       -crypto AES256-SHA1 `
       -ptype KRB5_NT_PRINCIPAL `
       -out app.keytab

setspn -L svc-app        # проверить, что SPN привязан и не дублируется (setspn -X)
```

**MIT Kerberos** (Linux KDC):

```bash
kadmin -q "addprinc -randkey HTTP/app.corp.local@CORP.LOCAL"
kadmin -q "ktadd -k /etc/app.keytab HTTP/app.corp.local@CORP.LOCAL"
# внимание: ktadd генерирует НОВЫЙ ключ (KVNO+1) — старые keytab-ы этого принципала станут невалидны;
# выгрузить текущий ключ без смены можно только локально на KDC: kadmin.local -q "ktadd -norandkey -k ..." 
```

**ktutil** — собрать keytab из известного пароля (не меняя ключ в KDC):

```bash
ktutil
ktutil:  addent -password -p HTTP/app.corp.local@CORP.LOCAL -k 3 -e aes256-cts-hmac-sha1-96
ktutil:  wkt app.keytab
ktutil:  quit
```

`-k` — KVNO, он должен совпадать с KVNO в KDC (для AD — атрибут `msDS-KeyVersionNumber` учётки).
AES-ключ зависит от соли, а у AD она не такая, как MIT строит по умолчанию из имени принципала.
В MIT krb5 1.17+ есть `addent -password -p ... -k 3 -f`: соль и enctype ktutil спросит у KDC.

### Проверка

```bash
klist -kte app.keytab                              # принципалы, KVNO, enctype, даты
kinit -kt app.keytab HTTP/app.corp.local@CORP.LOCAL # получить TGT по keytab — ключ верный?
klist                                              # тикет получен
curl --negotiate -u : https://app.corp.local/      # проверить SPNEGO с клиента в домене
```

### Вариант 1 (рекомендуемый): Kerberos в Keycloak, приложение получает JWT

```mermaid
flowchart LR
    B[Браузер в домене] -- Negotiate --> KC[Keycloak<br/>User Federation: LDAP/Kerberos<br/>keytab HTTP/kc.corp.local]
    KC -- OIDC code -> JWT --> APP[Django / FastAPI]
    KC -. LDAP .-> AD[(Active Directory)]
```

- В Keycloak: **User Federation → LDAP** (синхронизация пользователей и групп из AD) с включённым
  *Allow Kerberos authentication*, или отдельный провайдер **Kerberos**. Указываются Kerberos realm,
  server principal `HTTP/kc.corp.local@CORP.LOCAL` и путь к keytab.
- В **Authentication → flows** шаг *Kerberos* ставится в `Alternative` (или `Required`).
- Браузер логинится в Keycloak без пароля, приложение **про keytab не знает** — оно получает обычный JWT.
- Keytab делается на SPN **Keycloak**, а не приложения.

### Вариант 2: Kerberos на веб-сервере, Django доверяет `REMOTE_USER`

Когда Keycloak нет. Nginx / Apache с `mod_auth_gssapi` проверяет тикет и передаёт имя пользователя:

```apache
<Location />
    AuthType GSSAPI
    AuthName "Corp SSO"
    GssapiCredStore keytab:/etc/httpd/app.keytab
    GssapiLocalName On          # ivan@CORP.LOCAL -> ivan
    Require valid-user
</Location>
```

```python
# settings.py (Django под Apache mod_wsgi -> REMOTE_USER в request.META)
MIDDLEWARE += ["django.contrib.auth.middleware.RemoteUserMiddleware"]   # после AuthenticationMiddleware
AUTHENTICATION_BACKENDS = ["django.contrib.auth.backends.RemoteUserBackend"]

# Если перед Django reverse proxy, имя приходит заголовком:
# class ProxyRemoteUserMiddleware(RemoteUserMiddleware):
#     header = "HTTP_X_REMOTE_USER"
```

> Заголовку можно доверять, **только** если до Django нельзя достучаться в обход прокси,
> а прокси затирает входящий `X-Remote-User` от клиента. Иначе любой подделает пользователя.

Для Nginx модуль SPNEGO сторонний (`spnego-http-auth-nginx-module`), поэтому чаще берут Apache
или делают Kerberos в Keycloak.

### Частые проблемы

| Симптом | Причина |
|---|---|
| Браузер шлёт `Negotiate TlRMTVNT...` (NTLM) вместо Kerberos | Нет SPN для этого имени, сайт открыт по IP или по CNAME, браузер не считает сайт доверенным (Intranet zone, `AuthServerAllowlist` в Chrome/Edge, `network.negotiate-auth.trusted-uris` в Firefox) |
| `Server not found in Kerberos database` | SPN не зарегистрирован или зарегистрирован на другое имя хоста |
| SPN mismatch / `Wrong principal in request` | Клиент строит SPN по каноническому имени из **DNS**: CNAME → A-запись, reverse DNS (PTR). Keytab должен быть на это каноническое имя |
| Дубли SPN | Один SPN на двух учётках → тикеты не расшифровываются (`setspn -X`) |
| `Clock skew too great` | Расхождение времени больше 5 минут (`clockskew` в `krb5.conf` по умолчанию 300 с) — нужен NTP на сервере |
| `Decrypt integrity check failed` / `Key version mismatch` | Сменили пароль учётки или сделали новый `ktadd` → KVNO в keytab устарел |
| Не тот enctype | В keytab только RC4, а домен требует AES (или наоборот); флаги учётки «supports AES 128/256» |
| Работает с ПК, не работает из контейнера | В контейнере нет `krb5.conf` / DNS домена / синхронного времени |

## Источники

- [Keycloak — Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/) (OIDC endpoints, Audience mapper, Kerberos)
- [Keycloak — Securing apps: OIDC endpoints](https://www.keycloak.org/securing-apps/oidc-layers)
- [Keycloak 17 — migration to Quarkus (без `/auth`)](https://www.keycloak.org/migration/migrating-to-quarkus)
- [mozilla-django-oidc](https://mozilla-django-oidc.readthedocs.io/)
- [MIT Kerberos — ktutil](https://web.mit.edu/kerberos/krb5-latest/doc/admin/admin_commands/ktutil.html), [kadmin](https://web.mit.edu/kerberos/krb5-latest/doc/admin/admin_commands/kadmin_local.html)
- [Microsoft — ktpass](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/ktpass), [setspn](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/setspn)
- [mod_auth_gssapi](https://github.com/gssapi/mod_auth_gssapi)
- [Django — Authentication using `REMOTE_USER`](https://docs.djangoproject.com/en/5.2/howto/auth-remote-user/)
- [RFC 4559 — SPNEGO для HTTP](https://www.rfc-editor.org/rfc/rfc4559)
