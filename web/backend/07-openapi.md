# OpenAPI: лучшие практики (для FastAPI, Django Ninja и кодогенерации)

OpenAPI-схема — **контракт** между бэкендом и фронтендом. Из неё генерируются типы и хуки
([Orval / openapi-ts](../frontend/orval-openapi-codegen.md)), моки, тесты, Swagger UI.
Плохая схема → уродливые имена (`useApiV1InvoicesListGetInvoicesGet`) и `any` на фронте.

## 1. Короткий осмысленный `operationId`

Из него генераторы берут имена функций и хуков. По умолчанию он длинный: FastAPI склеивает имя функции, путь и метод
(`list_invoices_api_v1_invoices_get`), Ninja — модуль и имя функции (`billing_api_list_invoices`). Проверил на FastAPI 0.165 и Ninja 1.8.

```python
# Django Ninja — точечно
@router.get("/invoices", response=list[InvoiceOut], operation_id="getInvoices")
def list_invoices(request): ...

# Django Ninja — глобально: operationId = имя функции в camelCase
class MyNinjaAPI(NinjaAPI):
    def get_openapi_operation_id(self, operation) -> str:
        name = operation.view_func.__name__              # list_invoices
        head, *tail = name.split("_")
        return head + "".join(w.title() for w in tail)   # listInvoices

api = MyNinjaAPI()
```

```python
# FastAPI — глобально
from fastapi.routing import APIRoute

def generate_unique_id(route: APIRoute) -> str:
    return route.name                                 # имя функции; следите за уникальностью!
    # или f"{route.tags[0]}-{route.name}"             # вариант из документации FastAPI

app = FastAPI(generate_unique_id_function=generate_unique_id)
```

## 2. Теги по доменам

`tags=["invoices"]` на роутере. Без тегов всё падает в `default`, а Orval в режиме `tags-split`
не сможет разложить код по файлам `invoices/`, `users/`.

## 3. Описывать все ответы, включая ошибки

FastAPI по умолчанию документирует только успешный ответ и 422 (если у ручки есть параметры), Ninja — только объявленные в `response`. Единая схема ошибки + явные коды:

```python
class ErrorOut(Schema):
    detail: str
    code: str | None = None

@router.get(
    "/invoices/{invoice_id}",
    response={200: InvoiceOut, 403: ErrorOut, 404: ErrorOut},
    operation_id="getInvoiceById",
)
def get_invoice(request, invoice_id: int): ...
```

```python
# FastAPI
@app.get("/invoices/{invoice_id}", response_model=InvoiceOut,
         responses={403: {"model": ErrorOut}, 404: {"model": ErrorOut}})
```

Стандарт формата ошибок — [RFC 9457 Problem Details](https://www.rfc-editor.org/rfc/rfc9457)
(июль 2023, заменил RFC 7807): поля `type`, `title`, `status`, `detail`, `instance`, тип `application/problem+json`.
Так из коробки делает Huma в Go.

## 4. Разные схемы под разные задачи

| Схема | Назначение |
|---|---|
| `InvoiceCreateIn` | только поля, которые клиент вправе задать |
| `InvoiceUpdatePatch` | все поля опциональны (PATCH) |
| `InvoiceOut` | полный ответ |
| `InvoiceShortOut` | для списков |

- Одна схема на вход и выход = риск [mass assignment](../../security/appsec/mass-assignment.md).
- **Уникальные имена схем** во всём API. Два `ItemOut` в разных модулях → генератор переименует
  один в `BillingSchemasItemOut`.
- **Enum вместо строк**: `class Status(StrEnum)` → TS-union `'draft' | 'paid'` вместо `string`.
- Деньги — `Decimal` (в JSON строкой), даты — `datetime` с таймзоной (`format: date-time`).

## 5. Единые конверты

- Пагинация одного вида везде: `{"items": [...], "count": 100}`
  (Ninja: `@paginate(PageNumberPagination)`, FastAPI: `fastapi-pagination`).
- Ограничивайте `limit` (`le=100`) — это и про [безопасность](../../security/appsec/README.md).

## 6. Контракт в CI

```yaml
# .github/workflows/openapi.yml (идея)
- run: python manage.py export_openapi_schema --output openapi.json   # Ninja
# или: python -c "import json; from app.main import app; print(json.dumps(app.openapi()))" > openapi.json
- run: npx @redocly/cli lint openapi.json
- run: docker run --rm -v "$PWD:/specs" tufin/oasdiff breaking /specs/main-openapi.json /specs/openapi.json --fail-on ERR
- run: npx orval                                                          # фронт собирается?
```

- Коммитить `openapi.json` в репозиторий — ревью видит изменения контракта в diff.
- `oasdiff breaking` ловит удалённые поля, сменённые типы, новые обязательные параметры.
- oasdiff — Go-утилита (Docker, `brew install oasdiff`, `go install github.com/oasdiff/oasdiff@latest`,
  GitHub Action `oasdiff/oasdiff-action`). **Не** `npx oasdiff`: пакет `oasdiff` в npm — заглушка npm security
  (`0.0.1-security`), а не этот инструмент.

## 7. Прод

- Закрыть `/docs` и `/openapi.json` снаружи: FastAPI `docs_url=None, redoc_url=None, openapi_url=None`,
  Ninja `NinjaAPI(docs_url=None)` или `docs_decorator=staff_member_required`.
- Описать `securitySchemes` (Bearer / cookie), чтобы в Swagger работала кнопка Authorize.

## Чеклист

- [ ] `operationId` короткие и уникальные
- [ ] теги на всех роутерах
- [ ] коды ошибок и `ErrorOut` описаны
- [ ] `In` / `Patch` / `Out` раздельно, имена уникальны
- [ ] enum-ы, `Decimal`, `datetime`
- [ ] единая пагинация с лимитом
- [ ] схема в репо + lint + breaking-diff в CI
- [ ] docs закрыты на проде

## Источники

- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0)
- [FastAPI — Generating SDKs (operationId)](https://fastapi.tiangolo.com/advanced/generate-clients/)
- [Django Ninja — OpenAPI operationId](https://django-ninja.dev/guide/openapi/)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457)
- [oasdiff](https://github.com/oasdiff/oasdiff), [Redocly CLI](https://redocly.com/docs/cli/)
