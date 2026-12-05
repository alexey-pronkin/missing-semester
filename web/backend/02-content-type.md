# Content-Type: FastAPI vs Django vs DRF vs Ninja

Поведение проверено тестами:
[examples/fastapi_basics](examples/fastapi_basics) (FastAPI 0.165) и
[examples/django_drf_ninja](examples/django_drf_ninja) (Django 5.2 / 6.1, DRF 3.18, Ninja 1.8).

`Content-Type` — заголовок, который говорит, **в каком формате тело**: `application/json`,
`application/x-www-form-urlencoded`, `multipart/form-data`, `text/plain`, `application/xml`...

- В **запросе** его ставит клиент — сервер решает, как парсить тело.
- В **ответе** его ставит сервер — клиент решает, как показывать/парсить.

## Ответ (Response)

### FastAPI

По умолчанию — `application/json` (`JSONResponse`).

```python
from fastapi import FastAPI, Response
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse

app = FastAPI()

# 1. Разово: Response(media_type=...)
@app.get("/xml")
def get_xml():
    return Response("<root><status>ok</status></root>", media_type="application/xml")

# 2. Готовые классы — тип попадёт и в OpenAPI (/docs)
@app.get("/page", response_class=HTMLResponse)      # text/html; charset=utf-8
def page():
    return "<h1>Привет!</h1>"

# 3. Свой класс ответа — для vendor-типов
class VendorJSONResponse(JSONResponse):
    media_type = "application/vnd.custom+json"

@app.get("/vendor", response_class=VendorJSONResponse)
def vendor():
    return {"status": "ok"}
```

Другие классы: `PlainTextResponse` (`text/plain`), `FileResponse` (тип по расширению),
`StreamingResponse` (`text/event-stream` для SSE, `text/csv`...), `RedirectResponse`.

> **Ловушка.** Часто советуют так:
> ```python
> @app.get("/custom")
> def get_data(response: Response):
>     response.headers["Content-Type"] = "application/vnd.custom+json"
>     return {"status": "ok"}
> ```
> В FastAPI 0.165 в ответе окажется **два** заголовка: `application/json` и ваш
> (тест `test_setting_content_type_on_injected_response_duplicates_header`).
> Для смены типа беру `response_class` или возвращаю `Response`/`JSONResponse(media_type=...)`.
> Внедрённый `response: Response` подходит для **других** заголовков и cookies.

### Django

По умолчанию `HttpResponse` → `text/html; charset=utf-8`.

```python
from django.http import HttpResponse, JsonResponse, FileResponse, StreamingHttpResponse

def get_xml(request):
    return HttpResponse("<root/>", content_type="application/xml")

def get_json(request):
    return JsonResponse({"status": "ok"})          # application/json
    # JsonResponse([1, 2], safe=False)             # не-dict нужно разрешить явно
```

## Запрос (Request): кто и как проверяет

### FastAPI: тип тела задаётся аннотацией параметра

| Параметр | Ожидаемый Content-Type |
|---|---|
| Pydantic-модель / `dict` | `application/json` (и `*+json`) |
| `Form()` | `application/x-www-form-urlencoded` или `multipart/form-data` |
| `File()` / `UploadFile` | `multipart/form-data` (нужен пакет `python-multipart`) |
| `Body(media_type=...)` | влияет **только на документацию** OpenAPI |

### Django: ничего не проверяет

- `request.content_type` — тип из заголовка, `request.body` — сырые байты.
- `request.POST` / `request.FILES` заполняются **только** для form-urlencoded и multipart.
  Для JSON `request.POST` пустой, парсить руками: `json.loads(request.body)`.

### DRF: парсеры

`parser_classes` (по умолчанию `JSONParser`, `FormParser`, `MultiPartParser`) выбирают парсер по заголовку.
Не нашёлся — 415.

### Django Ninja: тоже не проверяет

Ninja парсит тело как JSON **независимо от заголовка** — JSON с `text/plain` будет принят (проверено тестом).

## Что будет при неправильном запросе

| Ситуация | FastAPI | Чистый Django | DRF | Django Ninja |
|---|---|---|---|---|
| JSON с `Content-Type: text/plain` | **422** `model_attributes_type` («Input should be a valid dictionary or object...») | 200 — view сам решает | **415** `Unsupported media type "text/plain" in request.` | 200 — тело распарсено как JSON |
| JSON без `Content-Type` | 422 (с 0.132.0; раньше парсился как JSON) | как сделает view | 415 | 200 |
| Битый JSON | **422** `json_invalid` | `JSONDecodeError` → **500**, если не поймать | **400** `JSON parse error` | **400** |
| Валидный JSON, не та схема | **422** с деталями по полям | — | **400** (ошибки сериализатора) | **422** |
| Лишние поля | игнор; с `extra="forbid"` → **422** `extra_forbidden` | — | игнор | игнор (по умолчанию) |
| Форма вместо JSON / JSON вместо формы | 422 (`missing`) | — | парсится, если парсер включён | — |

> Поведение FastAPI для запросов без `Content-Type` менялось между версиями. С 0.132.0 FastAPI по умолчанию
> отклоняет JSON-тело без корректного `Content-Type` (`FastAPI(strict_content_type=False)` возвращает старое поведение).
> Причина — CSRF: `fetch()` с телом-`Blob` уходит без `Content-Type` и без CORS preflight.
> Если поведение важно, фиксирую его тестом, как в примере.

## Как правильно проверять в чистом Django

```python
import json
from django.http import JsonResponse

def create_item(request):
    if request.content_type != "application/json":
        return JsonResponse({"error": "Expected application/json"}, status=415)
    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON"}, status=400)
    return JsonResponse({"received": data})
```

Если таких view много, выношу это в декоратор `@require_json` или перехожу на Ninja/DRF.

## Проверить руками

```bash
curl -i -X POST localhost:8000/items -H 'Content-Type: text/plain' -d '{"name": "a"}'
curl -i -X POST localhost:8000/items -H 'Content-Type: application/json' -d '{oops'
```

## Коды, которые стоит запомнить

- **400 Bad Request** — тело не распарсилось.
- **415 Unsupported Media Type** — формат тела не поддерживается.
- **422 Unprocessable Content** — формат понятен, но данные не прошли валидацию
  (название из RFC 9110; раньше, в RFC 4918, — Unprocessable Entity).
- **406 Not Acceptable** — сервер не может отдать формат из заголовка `Accept` (обратная сторона content negotiation).

## Источники

- [FastAPI — Custom Response](https://fastapi.tiangolo.com/advanced/custom-response/)
- [FastAPI — Request Files](https://fastapi.tiangolo.com/tutorial/request-files/)
- [Django — Request and response objects](https://docs.djangoproject.com/en/5.2/ref/request-response/)
- [FastAPI — Strict Content-Type Checking](https://fastapi.tiangolo.com/advanced/strict-content-type/)
- [DRF — Parsers](https://www.django-rest-framework.org/api-guide/parsers/)
- [RFC 9110, §15.5 — коды 4xx](https://www.rfc-editor.org/rfc/rfc9110#section-15.5)
