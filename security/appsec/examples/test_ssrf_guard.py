"""Run: uv run --no-project --with pytest pytest -q -p no:cacheprovider"""

import socket

import pytest

from ssrf_guard import SSRFError, validate_url


def fake_dns(mapping):
    def _getaddrinfo(host, port, *args, **kwargs):
        if host not in mapping:
            raise socket.gaierror("not found")
        result = []
        for ip in mapping[host]:
            family = socket.AF_INET6 if ":" in ip else socket.AF_INET
            sockaddr = (ip, port, 0, 0) if family == socket.AF_INET6 else (ip, port)
            result.append((family, socket.SOCK_STREAM, 6, "", sockaddr))
        return result

    return _getaddrinfo


@pytest.fixture(autouse=True)
def dns(monkeypatch):
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        fake_dns(
            {
                "example.com": ["93.184.215.14"],
                "127.0.0.1": ["127.0.0.1"],
                "169.254.169.254": ["169.254.169.254"],
                "metadata.evil.test": ["169.254.169.254"],  # домен, указывающий на метаданные
                "internal.evil.test": ["10.0.0.5"],
                "mixed.evil.test": ["93.184.215.14", "192.168.1.1"],
                "v6-loopback.test": ["::1"],
                "v6-ula.test": ["fd00::1"],
                "v6-linklocal.test": ["fe80::1"],
                "v4-mapped.test": ["::ffff:127.0.0.1"],
                "zero.test": ["0.0.0.0"],
            }
        ),
    )


def test_public_ok():
    host, ip, port = validate_url("https://example.com/avatar.png")
    assert (host, ip, port) == ("example.com", "93.184.215.14", 443)


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1/admin",
        "http://169.254.169.254/latest/meta-data/",
        "http://metadata.evil.test/",
        "http://internal.evil.test/",
        "http://mixed.evil.test/",
        "http://v6-loopback.test/",
        "http://v6-ula.test/",
        "http://v6-linklocal.test/",
        "http://v4-mapped.test/",
        "http://zero.test/",
    ],
)
def test_internal_addresses_blocked(url):
    with pytest.raises(SSRFError):
        validate_url(url)


@pytest.mark.parametrize(
    "url",
    [
        "file:///etc/passwd",
        "gopher://example.com/",
        "http://user:pass@example.com/",
        "http://example.com:6379/",  # redis
        "http://unknown.test/",
    ],
)
def test_bad_scheme_port_credentials_dns(url):
    with pytest.raises(SSRFError):
        validate_url(url)


def test_allowlist():
    validate_url("https://example.com/", allowed_hosts={"example.com"})
    with pytest.raises(SSRFError):
        validate_url("https://example.com/", allowed_hosts={"cdn.example.org"})
