"""Django vs DRF vs Django Ninja: Content-Type, ошибки, auth с ролями.

Один файл, без проекта: settings.configure() прямо в тесте.

Run:
    uv run --no-project --with django --with djangorestframework --with django-ninja \
        --with pytest pytest -q
"""

import json

import django
from django.conf import settings

settings.configure(
    DEBUG=False,
    SECRET_KEY="test",
    ROOT_URLCONF=__name__,
    ALLOWED_HOSTS=["testserver"],
    INSTALLED_APPS=[
        "django.contrib.contenttypes",
        "django.contrib.auth",
        "rest_framework",
        "ninja",
    ],
    MIDDLEWARE=[],
    DATABASES={},
    REST_FRAMEWORK={
        "DEFAULT_AUTHENTICATION_CLASSES": [],
        "DEFAULT_PERMISSION_CLASSES": [],
        "UNAUTHENTICATED_USER": None,
    },
)
django.setup()

from django.http import JsonResponse  # noqa: E402
from django.test import Client  # noqa: E402
from django.urls import path  # noqa: E402
from django.views.decorators.csrf import csrf_exempt  # noqa: E402
from ninja import NinjaAPI, Schema  # noqa: E402
from ninja.errors import HttpError  # noqa: E402
from ninja.security import HttpBearer  # noqa: E402
from rest_framework.response import Response as DRFResponse  # noqa: E402
from rest_framework.views import APIView  # noqa: E402


# ---------------- чистый Django ----------------
@csrf_exempt
def naive_view(request):
    """Ничего не проверяет: доверяет телу."""
    data = json.loads(request.body)  # text/plain или мусор -> JSONDecodeError -> 500
    return JsonResponse({"received": data, "post": dict(request.POST)})


@csrf_exempt
def strict_view(request):
    if request.content_type != "application/json":
        return JsonResponse({"error": "Expected application/json"}, status=415)
    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON"}, status=400)
    return JsonResponse({"received": data})


# ---------------- DRF ----------------
class DRFItems(APIView):
    def post(self, request):
        return DRFResponse({"received": request.data})


# ---------------- Django Ninja ----------------
api = NinjaAPI(urls_namespace="test")

TOKENS = {"t-user": {"sub": "u1", "roles": {"user"}}, "t-admin": {"sub": "a1", "roles": {"admin"}}}


class KeycloakLikeAuth(HttpBearer):
    """Роли проверяем прямо в auth-классе: HttpError из authenticate
    превращается Ninja в соответствующий HTTP-ответ."""

    def __init__(self, roles: set[str] | None = None):
        super().__init__()
        self.roles = roles or set()

    def authenticate(self, request, token):
        user = TOKENS.get(token)
        if user is None:
            return None  # -> 401
        if self.roles and not (user["roles"] & self.roles):
            raise HttpError(403, "Not enough permissions")
        return user  # -> request.auth


class ItemIn(Schema):
    name: str


@api.post("/items")
def ninja_create(request, item: ItemIn):
    return {"name": item.name}


@api.get("/me", auth=KeycloakLikeAuth())
def ninja_me(request):
    return {"sub": request.auth["sub"]}


@api.get("/admin", auth=KeycloakLikeAuth(roles={"admin"}))
def ninja_admin(request):
    return {"ok": True}


urlpatterns = [
    path("naive/", naive_view),
    path("strict/", strict_view),
    path("drf/", DRFItems.as_view()),
    path("ninja/", api.urls),
]

client = Client(raise_request_exception=False)


# ================= ТЕСТЫ =================
def test_django_does_not_check_content_type():
    r = client.post("/naive/", data='{"a": 1}', content_type="text/plain")
    assert r.status_code == 200  # Django молча принял JSON под text/plain
    assert r.json()["received"] == {"a": 1}


def test_django_request_post_empty_for_json():
    r = client.post("/naive/", data='{"a": 1}', content_type="application/json")
    assert r.json()["post"] == {}  # request.POST парсит только form/multipart


def test_django_garbage_body_is_500():
    r = client.post("/naive/", data="not json", content_type="text/plain")
    assert r.status_code == 500


def test_django_strict_view():
    assert client.post("/strict/", data="{}", content_type="text/plain").status_code == 415
    assert client.post("/strict/", data="{oops", content_type="application/json").status_code == 400


def test_drf_415():
    r = client.post("/drf/", data='{"a": 1}', content_type="text/plain")
    assert r.status_code == 415
    assert r.json() == {"detail": 'Unsupported media type "text/plain" in request.'}


def test_drf_json_ok():
    r = client.post("/drf/", data='{"a": 1}', content_type="application/json")
    assert r.status_code == 200


def test_ninja_json_ok():
    r = client.post("/ninja/items", data='{"name": "x"}', content_type="application/json")
    assert r.status_code == 200


def test_ninja_does_not_check_content_type():
    # В отличие от FastAPI, Ninja парсит тело как JSON независимо от заголовка.
    r = client.post("/ninja/items", data='{"name": "x"}', content_type="text/plain")
    assert r.status_code == 200


def test_ninja_invalid_json_is_400():
    r = client.post("/ninja/items", data="{oops", content_type="application/json")
    assert r.status_code == 400


def test_ninja_validation_error_is_422():
    r = client.post("/ninja/items", data='{"title": "x"}', content_type="application/json")
    assert r.status_code == 422


def test_ninja_auth_and_roles():
    assert client.get("/ninja/me").status_code == 401
    assert client.get("/ninja/me", HTTP_AUTHORIZATION="Bearer t-user").json() == {"sub": "u1"}
    assert client.get("/ninja/admin", HTTP_AUTHORIZATION="Bearer t-user").status_code == 403
    assert client.get("/ninja/admin", HTTP_AUTHORIZATION="Bearer t-admin").status_code == 200
