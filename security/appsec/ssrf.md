# SSRF: подделка запросов со стороны сервера

Фильтр проверен тестами: [examples/](examples) (17 тестов, без сети).

**SSRF** (Server-Side Request Forgery): сервер делает HTTP-запрос по URL, который прислал пользователь,
и атакующий направляет этот запрос **во внутреннюю сеть**, куда сам доступа не имеет.
OWASP API Top 10 (2023): **API7**.

## Где возникает

- загрузка аватарки или файла «по ссылке»;
- превью ссылок (unfurl), парсинг OpenGraph;
- вебхуки: пользователь сам указывает URL для уведомлений;
- генерация PDF из HTML (`<img src="http://...">` внутри HTML);
- импорт по URL (RSS, iCal, CSV), интеграции «укажите адрес вашего сервера»;
- LLM-агенты с инструментом `fetch_url`.

## Что достают

| Цель | Адрес |
|---|---|
| Сервисы на самом сервере | `http://127.0.0.1:8000/admin`, `http://localhost:6379` (Redis), `:9200` (Elasticsearch) |
| Метаданные облака (ключи IAM!) | `http://169.254.169.254/latest/meta-data/` (AWS); тот же IP у GCP (`metadata.google.internal`, нужен заголовок `Metadata-Flavor: Google`) и Azure (заголовок `Metadata: true`). Обязательный заголовок спасает, если атакующий управляет только URL, но не если он может задать и заголовки |
| Внутренняя сеть | `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, сервисы Kubernetes `*.svc.cluster.local` |
| Другие схемы | `file:///etc/passwd`, `gopher://` (сырые TCP-команды в Redis), `dict://` |

## Почему наивная проверка не работает

```python
# УЯЗВИМО: проверка строки
if "127.0.0.1" in url or "localhost" in url:
    raise ValueError
```

Обходы: `http://2130706433/` (127.0.0.1 в десятичном виде), `http://0x7f.1/`, `http://[::1]/`,
`http://[::ffff:127.0.0.1]/`, `http://0.0.0.0/`, домен `evil.test` с A-записью на `169.254.169.254`,
редирект с внешнего сайта на внутренний адрес.

**DNS rebinding:** при проверке домен резолвится в публичный IP, а при самом запросе (через секунду, TTL=0)
уже во внутренний. Поэтому IP нужно **проверить и использовать тот же самый**.

## Как защищаться

1. **Allowlist доменов**, если это возможно (аватарки только с `cdn.example.com`). Это самая сильная защита.
2. Только `http` и `https`, только порты 80 и 443, без `user:pass@`.
3. **Резолвить DNS самим** и проверять **все** IP через модуль `ipaddress`:
   private, loopback, link-local, multicast, reserved, unspecified, IPv6 (`::1`, `fc00::/7`, `fe80::/10`),
   IPv4-mapped IPv6.
4. **Подключаться к проверенному IP** (Host-заголовок и SNI ставить по домену), иначе DNS rebinding.
5. **Редиректы:** отключить (`follow_redirects=False`) или проверять каждый hop тем же фильтром.
6. Таймауты, лимит размера ответа, не отдавать пользователю сырой ответ или текст ошибки.
7. **Сетевой уровень:** исходящий трафик через egress-прокси (Smokescreen и аналоги), NetworkPolicy в Kubernetes,
   на AWS **IMDSv2** (метаданные требуют PUT-токен, простым GET их не достать) и hop limit = 1.

## Рабочий фильтр

Полный код: [examples/ssrf_guard.py](examples/ssrf_guard.py).

```python
import ipaddress
import socket
from urllib.parse import urlsplit

def is_public_ip(ip) -> bool:
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped                          # ::ffff:127.0.0.1 проверяем как 127.0.0.1
    return not (ip.is_private or ip.is_loopback or ip.is_link_local
                or ip.is_multicast or ip.is_reserved or ip.is_unspecified)

def validate_url(url: str, allowed_hosts: set[str] | None = None) -> tuple[str, str, int]:
    parts = urlsplit(url)
    if parts.scheme not in {"http", "https"}:
        raise SSRFError("scheme")
    if parts.username or parts.password:
        raise SSRFError("credentials in URL")
    host = parts.hostname
    port = parts.port or (443 if parts.scheme == "https" else 80)
    if not host or port not in {80, 443}:
        raise SSRFError("host/port")
    if allowed_hosts is not None and host not in allowed_hosts:
        raise SSRFError("not in allowlist")

    infos = socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)
    ips = {ipaddress.ip_address(info[4][0].split("%")[0]) for info in infos}
    if not ips or any(not is_public_ip(ip) for ip in ips):   # хоть один внутренний -> отказ
        raise SSRFError("non-public address")
    return host, str(sorted(ips, key=str)[0]), port          # подключаться к ЭТОМУ ip
```

Использование: подключиться к возвращённому `ip`, передать `Host: host`, редиректы выключить.
В `httpx` это делается своим transport. Проще и надёжнее вынести исходящие запросы в egress-прокси,
который выполняет ту же проверку на своей стороне.

Развёртка `ipv4_mapped` нужна для старых патч-версий Python: в актуальных (проверил 3.11.18, 3.12.12, 3.13.11, 3.14.10)
`ipaddress.ip_address("::ffff:127.0.0.1").is_loopback` уже `True`, но явная проверка не мешает.

Тесты ([test_ssrf_guard.py](examples/test_ssrf_guard.py)) подменяют `socket.getaddrinfo` через `monkeypatch`
и проверяют: публичный адрес проходит; `127.0.0.1`, `169.254.169.254`, домен с A-записью на метаданные,
`10.x`, смешанные A-записи, `::1`, `fd00::1`, `fe80::1`, `::ffff:127.0.0.1`, `0.0.0.0` блокируются;
`file://`, `gopher://`, `user:pass@`, порт 6379 и несуществующий домен отклоняются; allowlist работает.

```bash
cd security/appsec/examples
uv run --no-project --with pytest pytest -q -p no:cacheprovider
```

## Источники

- [OWASP API7:2023 Server Side Request Forgery](https://owasp.org/API-Security/editions/2023/en/0xa7-server-side-request-forgery/)
- [OWASP SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html)
- [AWS: IMDSv2](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configuring-instance-metadata-service.html)
- [GCP: VM metadata](https://cloud.google.com/compute/docs/metadata/querying-metadata)
- [Azure: Instance Metadata Service](https://learn.microsoft.com/en-us/azure/virtual-machines/instance-metadata-service)
- [Python — `ipaddress`](https://docs.python.org/3/library/ipaddress.html)
