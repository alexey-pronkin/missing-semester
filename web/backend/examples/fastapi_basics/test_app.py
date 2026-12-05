"""Тесты = документация поведения. Если версия FastAPI изменит поведение — тест упадёт."""

import pytest
from fastapi.testclient import TestClient

import app as app_module
from app import User, app, get_current_user

client = TestClient(app)
ALICE = {"Authorization": "Bearer token-alice"}
BOB = {"Authorization": "Bearer token-bob"}


@pytest.fixture(autouse=True)
def _clean_overrides():
    yield
    app.dependency_overrides.clear()


# ---------------- DI ----------------
def test_no_token_is_401():
    r = client.get("/me")
    assert r.status_code == 401
    assert r.headers["www-authenticate"] == "Bearer"


def test_roles():
    assert client.get("/admin/stats", headers=ALICE).status_code == 403
    assert client.get("/admin/stats", headers=BOB).status_code == 200


def test_dependency_override_in_tests():
    app.dependency_overrides[get_current_user] = lambda: User(sub="test", roles={"admin"})
    r = client.get("/admin/stats")  # без токена!
    assert r.status_code == 200
    assert r.json()["requested_by"] == "test"


def test_yield_dependency_closes_session():
    app_module.OPENED_SESSIONS.clear()
    client.get("/invoices/1", headers=ALICE)
    assert len(app_module.OPENED_SESSIONS) == 1
    assert app_module.OPENED_SESSIONS[0].closed


# ---------------- IDOR ----------------
def test_idor_unsafe_endpoint_leaks_foreign_invoice():
    r = client.get("/invoices/2/unsafe", headers=ALICE)
    assert r.status_code == 200
    assert r.json()["owner_sub"] == "bob"  # утечка!


def test_idor_safe_endpoint_returns_404():
    assert client.get("/invoices/1", headers=ALICE).status_code == 200
    assert client.get("/invoices/2", headers=ALICE).status_code == 404


# ---------------- Content-Type: вход ----------------
def test_json_ok():
    r = client.post("/items/json", json={"name": "a"})
    assert r.status_code == 200


def test_json_with_text_plain_is_rejected():
    r = client.post(
        "/items/json", content=b'{"name": "a"}', headers={"Content-Type": "text/plain"}
    )
    assert r.status_code == 422


def test_json_without_content_type_is_rejected():
    # В новых версиях FastAPI (strict content type) тело без Content-Type
    # не парсится как JSON. В старых версиях оно парсилось — проверяйте свою версию.
    r = client.post("/items/json", content=b'{"name": "a"}')
    assert r.status_code == 422


def test_invalid_json_is_422_json_invalid():
    r = client.post(
        "/items/json", content=b"{oops", headers={"Content-Type": "application/json"}
    )
    assert r.status_code == 422
    assert r.json()["detail"][0]["type"] == "json_invalid"


def test_extra_field_forbidden():
    r = client.post("/items/json", json={"name": "a", "is_admin": True})
    assert r.status_code == 422
    assert r.json()["detail"][0]["type"] == "extra_forbidden"


def test_form_ok_and_json_to_form_is_422():
    assert client.post("/items/form", data={"name": "a"}).status_code == 200
    assert client.post("/items/form", json={"name": "a"}).status_code == 422


# ---------------- Content-Type: выход ----------------
@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("/xml", "application/xml"),
        ("/page", "text/html; charset=utf-8"),
        ("/text", "text/plain; charset=utf-8"),
        ("/vendor-json", "application/vnd.custom+json"),
        ("/openapi.json", "application/json"),
    ],
)
def test_response_content_types(path, expected):
    assert client.get(path).headers["content-type"] == expected


def test_setting_content_type_on_injected_response_duplicates_header():
    r = client.get("/vendor-json-gotcha")
    assert r.headers.get_list("content-type") == [
        "application/json",
        "application/vnd.custom+json",
    ]
