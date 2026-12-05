# DRF vs Django Ninja (и как мигрировать)

Сравниваю DRF 3.18 и Django Ninja 1.8 (на них же гоняются тесты в [examples/django_drf_ninja](examples/django_drf_ninja)).

## Одно и то же?

Задача одна: REST API поверх Django (принять запрос → провалидировать → сходить в ORM → отдать JSON + документация).
Философия разная. При этом в одном проекте они **уживаются**: оба в итоге — обычные URL-паттерны Django.

| | Django REST Framework | Django Ninja |
|---|---|---|
| Стиль | Классы: `APIView`, `ViewSet`, `Router` | Функции + аннотации типов (стиль FastAPI) |
| Схемы/валидация | `Serializer`, `ModelSerializer` | Pydantic: `Schema`, `ModelSchema` |
| Скорость | Ниже: тяжёлые сериализаторы | Выше: pydantic-core на Rust |
| async | Нет: view синхронные, async — через сторонний `adrf` | `async def` из коробки (+ async ORM Django) |
| OpenAPI | Сторонний пакет (`drf-spectacular`) | Встроено: `/api/docs` |
| Content-Type | Строго: парсеры, 415 | Не проверяет (см. [Content-Type](02-content-type.md)) |
| Экосистема | Огромная: simplejwt, django-filter, djoser, guardian | Меньше, но код проще писать самому |
| Порог входа | «Магия» миксинов и ViewSet | Читается сверху вниз |

## Один эндпоинт — два стиля

**DRF**

```python
# serializers.py
class InvoiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Invoice
        fields = ["id", "title", "amount"]
        read_only_fields = ["id"]

# views.py
class InvoiceViewSet(viewsets.ModelViewSet):
    serializer_class = InvoiceSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):                       # защита от IDOR — только свои
        return Invoice.objects.filter(owner=self.request.user)

    def perform_create(self, serializer):         # владелец из запроса, не из тела
        serializer.save(owner=self.request.user)

# urls.py
router = DefaultRouter()
router.register("invoices", InvoiceViewSet, basename="invoice")
```

Здесь за кадром 5 действий (list/retrieve/create/update/destroy) из миксинов `ModelViewSet` — именно это и делает DRF «чёрным ящиком».

**Django Ninja**

```python
# api.py
from django.shortcuts import get_object_or_404
from ninja import ModelSchema, Router, Schema
from ninja.security import django_auth

router = Router(auth=django_auth, tags=["invoices"])

class InvoiceIn(Schema):
    title: str
    amount: float

class InvoiceOut(ModelSchema):
    class Meta:
        model = Invoice
        fields = ["id", "title", "amount"]

@router.get("/", response=list[InvoiceOut])
def list_invoices(request):
    return Invoice.objects.filter(owner=request.auth)

@router.get("/{invoice_id}", response=InvoiceOut)
def get_invoice(request, invoice_id: int):
    return get_object_or_404(Invoice, id=invoice_id, owner=request.auth)

@router.post("/", response={201: InvoiceOut})
def create_invoice(request, payload: InvoiceIn):
    return 201, Invoice.objects.create(owner=request.auth, **payload.dict())
```

Явно видно все действия, схемы входа и выхода разделены, владелец берётся из `request.auth`.

## Вместе в одном проекте

```python
# urls.py
from django.urls import include, path
from ninja import NinjaAPI
from rest_framework.routers import DefaultRouter

router = DefaultRouter()          # старое API
api = NinjaAPI(version="2")       # новое API
api.add_router("/invoices", "billing.api.router")

urlpatterns = [
    path("api/v1/", include(router.urls)),
    path("api/v2/", api.urls),
]
```

## Что выбрать

- **Ninja** — новый проект, нравится FastAPI, нужен async, хочется Pydantic и Swagger без настройки.
- **DRF** — большой проект на DRF, нужны готовые пакеты (права на объект, фильтры, JWT), команда знает DRF.
- **Оба** — на время плавной миграции.

## План миграции DRF → Ninja (без остановки)

1. **Авторизацию не трогать.** Middleware, сессии, OIDC в `settings.py` остаются — Ninja их видит
   (`django_auth` читает `request.user`). См. [Keycloak и Kerberos](../../architecture/auth/keycloak-kerberos.md).
2. Поставить `django-ninja`, повесить `NinjaAPI` на `/api/v2/`.
3. Переносить **по одному ресурсу**: `ModelSerializer` → пара `XxxIn`/`XxxOut`, `ViewSet` → 3–5 явных функций.
4. Перед переносом **зафиксировать поведение тестами** (коды, поля ответа) и прогнать их на обеих версиях.
5. Фронтенд переключать по ресурсу (удобно, если клиент генерируется из OpenAPI — см. [OpenAPI](07-openapi.md)).
6. Удалить `djangorestframework`, когда уйдёт последний маршрут.

### Шпаргалка соответствий

| DRF | Ninja |
|---|---|
| `Serializer` / `ModelSerializer` | `Schema` / `ModelSchema` |
| `serializer.is_valid()` | автоматически, ошибка → 422 |
| `permission_classes` | `auth=` + проверки в коде/сервисе |
| `get_queryset()` с фильтром по user | `.filter(owner=request.auth)` в хендлере/selector |
| `pagination_class` | `@paginate(PageNumberPagination)` |
| `django-filter` `FilterSet` | `FilterSchema` + `filters: Query[MyFilter]` |
| `drf-spectacular` | встроенный `/docs` |
| `@action(detail=True)` | отдельная функция с явным путём |
| `APIException` | `HttpError(status, msg)` / `@api.exception_handler` |

## Источники

- [Django Ninja docs](https://django-ninja.dev/)
- [Django REST Framework](https://www.django-rest-framework.org/)
- [DRF — ViewSets](https://www.django-rest-framework.org/api-guide/viewsets/)
- [adrf — async для DRF](https://github.com/em1208/adrf)
- [drf-spectacular](https://drf-spectacular.readthedocs.io/)
