"""FastAPI basics: Dependency Injection, Content-Type, IDOR-safe lookups.

Run tests:
    uv run --no-project --with fastapi --with httpx --with python-multipart --with pytest pytest -q
"""

from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Annotated

from fastapi import Body, Depends, FastAPI, Form, HTTPException, Response, status
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict

app = FastAPI(title="fastapi-basics")


# --------------------------------------------------------------------------
# 1. "База данных" и зависимость с yield (открыть -> отдать -> закрыть)
# --------------------------------------------------------------------------
@dataclass
class FakeDB:
    invoices: dict[int, dict] = field(default_factory=dict)
    closed: bool = False

    def close(self) -> None:
        self.closed = True


DB_STATE = {
    1: {"id": 1, "title": "Alice invoice", "owner_sub": "alice"},
    2: {"id": 2, "title": "Bob invoice", "owner_sub": "bob"},
}

OPENED_SESSIONS: list[FakeDB] = []  # чтобы в тестах проверить, что сессия закрылась


def get_db() -> Iterator[FakeDB]:
    db = FakeDB(invoices=DB_STATE)
    OPENED_SESSIONS.append(db)
    try:
        yield db  # всё до yield — "setup", после — "teardown"
    finally:
        db.close()


DB = Annotated[FakeDB, Depends(get_db)]


# --------------------------------------------------------------------------
# 2. Текущий пользователь из Bearer-токена + проверка ролей (фабрика зависимостей)
# --------------------------------------------------------------------------
class User(BaseModel):
    sub: str
    roles: set[str] = set()


FAKE_TOKENS = {
    "token-alice": User(sub="alice", roles={"user"}),
    "token-bob": User(sub="bob", roles={"user", "admin"}),
}

bearer = HTTPBearer(auto_error=False)


def get_current_user(
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> User:
    if creds is None or creds.credentials not in FAKE_TOKENS:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return FAKE_TOKENS[creds.credentials]


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_roles(*roles: str):
    def checker(user: CurrentUser) -> User:
        if not user.roles & set(roles):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Not enough permissions")
        return user

    return checker


# --------------------------------------------------------------------------
# 3. Эндпоинты
# --------------------------------------------------------------------------
@app.get("/me")
def me(user: CurrentUser) -> User:
    return user


@app.get("/admin/stats")
def admin_stats(user: Annotated[User, Depends(require_roles("admin"))]) -> dict:
    return {"invoices": len(DB_STATE), "requested_by": user.sub}


@app.get("/invoices/{invoice_id}/unsafe")
def get_invoice_unsafe(invoice_id: int, user: CurrentUser, db: DB) -> dict:
    """IDOR: ищем только по id, владельца не проверяем."""
    invoice = db.invoices.get(invoice_id)
    if invoice is None:
        raise HTTPException(404, "Not found")
    return invoice


@app.get("/invoices/{invoice_id}")
def get_invoice(invoice_id: int, user: CurrentUser, db: DB) -> dict:
    """Безопасно: фильтр по id И по владельцу -> чужой счёт = 404."""
    invoice = db.invoices.get(invoice_id)
    if invoice is None or invoice["owner_sub"] != user.sub:
        raise HTTPException(404, "Not found")
    return invoice


# --------------------------------------------------------------------------
# 4. Content-Type: вход
# --------------------------------------------------------------------------
class ItemIn(BaseModel):
    model_config = ConfigDict(extra="forbid")  # лишние поля -> 422 (защита от mass assignment)
    name: str


@app.post("/items/json")
def create_item_json(item: ItemIn) -> ItemIn:
    return item


@app.post("/items/form")
def create_item_form(name: Annotated[str, Form()]) -> dict:
    return {"name": name}


@app.post("/items/raw")
def create_item_raw(payload: Annotated[str, Body(media_type="text/plain")]) -> dict:
    return {"len": len(payload)}


# --------------------------------------------------------------------------
# 5. Content-Type: выход
# --------------------------------------------------------------------------
@app.get("/xml")
def get_xml() -> Response:
    return Response("<root><status>ok</status></root>", media_type="application/xml")


@app.get("/page", response_class=HTMLResponse)
def get_page() -> str:
    return "<h1>Привет!</h1>"


@app.get("/text", response_class=PlainTextResponse)
def get_text() -> str:
    return "ok"


@app.get("/vendor-json-gotcha")
def vendor_json_gotcha(response: Response) -> dict:
    """ЛОВУШКА: FastAPI всё равно соберёт JSONResponse со своим Content-Type,
    и в ответе окажется ДВА заголовка: application/json и ваш."""
    response.headers["Content-Type"] = "application/vnd.custom+json"
    return {"status": "ok"}


class VendorJSONResponse(JSONResponse):
    media_type = "application/vnd.custom+json"


@app.get("/vendor-json", response_class=VendorJSONResponse)
def vendor_json() -> dict:
    """Правильно: свой класс ответа (и в OpenAPI тоже будет верный тип)."""
    return {"status": "ok"}
