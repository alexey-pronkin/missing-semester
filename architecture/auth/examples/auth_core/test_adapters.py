from typing import Annotated

import django
from django.conf import settings
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from adapters.fastapi_auth import build_auth
from auth_core import PermissionChecker, UserContext
from test_permissions import FakeDBProvider


def test_fastapi_adapter(validator, make_token):
    current_user, require = build_auth(validator, PermissionChecker(FakeDBProvider()))
    app = FastAPI()

    @app.post("/projects/{project_id}/invoices")
    def create_invoice(
        project_id: int, user: Annotated[UserContext, Depends(require("invoices", "write"))]
    ):
        return {"project": project_id, "by": user.sub}

    client = TestClient(app)
    auth = {"Authorization": f"Bearer {make_token()}"}
    assert client.post("/projects/5/invoices").status_code == 401
    assert client.post("/projects/5/invoices", headers={"Authorization": "Bearer junk"}).status_code == 401
    assert client.post("/projects/5/invoices", headers=auth).status_code == 200  # editor из БД
    assert client.post("/projects/6/invoices", headers=auth).status_code == 403


def test_ninja_adapter(validator, make_token):
    if not settings.configured:
        settings.configure(
            SECRET_KEY="t", ROOT_URLCONF=__name__, ALLOWED_HOSTS=["testserver"],
            INSTALLED_APPS=["ninja"], MIDDLEWARE=[], DATABASES={},
        )
        django.setup()
    from django.test import Client
    from django.urls import clear_url_caches, path
    from ninja import NinjaAPI

    from adapters.ninja_auth import KeycloakNinjaAuth, ensure_can

    checker = PermissionChecker(FakeDBProvider())
    api = NinjaAPI(auth=KeycloakNinjaAuth(validator), urls_namespace="t")

    @api.post("/projects/{project_id}/invoices")
    def create_invoice(request, project_id: int):
        ensure_can(checker, request, f"project:{project_id}", "invoices", "write")
        return {"by": request.auth.sub}

    global urlpatterns
    urlpatterns = [path("api/", api.urls)]
    clear_url_caches()

    client = Client()
    token = make_token()
    assert client.post("/api/projects/5/invoices").status_code == 401
    assert client.post("/api/projects/5/invoices", HTTP_AUTHORIZATION=f"Bearer {token}").status_code == 200
    assert client.post("/api/projects/6/invoices", HTTP_AUTHORIZATION=f"Bearer {token}").status_code == 403


urlpatterns = []
