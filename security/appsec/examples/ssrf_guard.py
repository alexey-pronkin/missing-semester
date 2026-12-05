"""SSRF guard: проверка URL перед серверным запросом.

Идея: разрешаем только http(s), резолвим DNS сами, проверяем КАЖДЫЙ IP,
и потом подключаемся именно к проверенному IP (защита от DNS rebinding).
"""

import ipaddress
import socket
from urllib.parse import urlsplit

ALLOWED_SCHEMES = {"http", "https"}
ALLOWED_PORTS = {80, 443}


class SSRFError(ValueError):
    pass


def is_public_ip(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    # IPv4-mapped IPv6 (::ffff:127.0.0.1) проверяем как IPv4
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return not (
        ip.is_private  # 10/8, 172.16/12, 192.168/16, fc00::/7, ...
        or ip.is_loopback  # 127.0.0.0/8, ::1
        or ip.is_link_local  # 169.254.0.0/16 (метаданные облака!), fe80::/10
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified  # 0.0.0.0, ::
    )


def validate_url(url: str, allowed_hosts: set[str] | None = None) -> tuple[str, str, int]:
    """Возвращает (host, ip, port). Подключаться нужно к ip, а Host-заголовок ставить host."""
    parts = urlsplit(url)
    if parts.scheme not in ALLOWED_SCHEMES:
        raise SSRFError(f"scheme not allowed: {parts.scheme!r}")
    if parts.username or parts.password:
        raise SSRFError("credentials in URL not allowed")
    host = parts.hostname
    if not host:
        raise SSRFError("no host")
    port = parts.port or (443 if parts.scheme == "https" else 80)
    if port not in ALLOWED_PORTS:
        raise SSRFError(f"port not allowed: {port}")
    if allowed_hosts is not None and host not in allowed_hosts:
        raise SSRFError(f"host not in allowlist: {host}")

    try:
        infos = socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)
    except socket.gaierror as exc:
        raise SSRFError(f"cannot resolve {host}") from exc

    ips = {ipaddress.ip_address(info[4][0].split("%")[0]) for info in infos}
    if not ips:
        raise SSRFError("no addresses")
    bad = [str(ip) for ip in ips if not is_public_ip(ip)]
    if bad:
        # Если хоть один адрес внутренний — отказ (иначе атакующий смешает A-записи)
        raise SSRFError(f"non-public address: {', '.join(sorted(bad))}")
    return host, str(sorted(ips, key=str)[0]), port
