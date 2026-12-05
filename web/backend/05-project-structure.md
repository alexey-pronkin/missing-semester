# Организация кода в FastAPI / Django

Единого стандарта (как [FSD](../frontend/fsd.md) во фронтенде) нет, но устоялись три подхода.
Обычно их **комбинируют**: снаружи модули по доменам, внутри — слои.

## 1. Модульный монолит: Package by Feature

Не раскладывать проект по техническим папкам (`models/`, `views/`, `schemas/`), из-за которых правка одной фичи задевает пять директорий.
Делить на **бизнес-домены**, внутри домена — слои.

```text
src/
├── auth/                 # Keycloak, роли, Casbin
│   ├── router.py         # транспорт: эндпоинты
│   ├── schemas.py        # Pydantic DTO
│   ├── services.py       # бизнес-логика
│   ├── models.py         # таблицы
│   └── exceptions.py
├── invoices/
│   ├── router.py
│   ├── schemas.py
│   ├── services.py
│   ├── repository.py     # или selectors.py в Django
│   └── models.py
└── shared/               # конфиг, клиент Redis, базовые ошибки, пагинация
```

- В Django это и есть **apps**. Главное — не делать одно огромное приложение `core`.
- В FastAPI так же устроен [fastapi-best-practices](https://github.com/zhanymkanov/fastapi-best-practices).

**Правило:** домены не лезут в таблицы друг друга. Если `invoices` нужен пользователь, он вызывает `auth.services.get_user(...)`, а не делает JOIN к чужой таблице.
Так домен потом можно вынести в отдельный сервис.

## 2. Слои: Router → Service → Repository → Model

| Слой | Файл | Что делает | Чего не делает |
|---|---|---|---|
| Транспорт | `router.py`, `api.py`, `schemas.py` | HTTP ⇄ Pydantic, текущий пользователь, коды ответов | Бизнес-правил, SQL |
| Сервис | `services.py`, `use_cases.py` | Бизнес-правила, проверка прав на объект (IDOR), транзакции, события | HTTP-объектов (`request`, `HTTPException`) |
| Доступ к данным | `repository.py`, `selectors.py` | Запросы к ORM, `select_related`, фильтры | Бизнес-решений |
| Модели | `models.py` | Описание таблиц | — |

### FastAPI + SQLAlchemy 2.0 (Data Mapper)

```python
# invoices/repository.py
class InvoiceRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_for_owner(self, invoice_id: int, owner_sub: str) -> Invoice | None:
        stmt = select(Invoice).where(Invoice.id == invoice_id, Invoice.owner_sub == owner_sub)
        return await self.session.scalar(stmt)

    def add(self, invoice: Invoice) -> None:
        self.session.add(invoice)

# invoices/services.py
class InvoiceNotFound(Exception): ...

class InvoiceService:
    def __init__(self, repo: InvoiceRepository, session: AsyncSession):
        self.repo, self.session = repo, session

    async def get(self, invoice_id: int, user: UserContext) -> Invoice:
        invoice = await self.repo.get_for_owner(invoice_id, user.sub)
        if invoice is None:
            raise InvoiceNotFound(invoice_id)     # доменная ошибка, не HTTPException
        return invoice

    async def create(self, data: InvoiceIn, user: UserContext) -> Invoice:
        invoice = Invoice(**data.model_dump(), owner_sub=user.sub)
        self.repo.add(invoice)
        await self.session.commit()
        return invoice

# invoices/router.py
def get_service(session: DBSession) -> InvoiceService:
    return InvoiceService(InvoiceRepository(session), session)

@router.get("/{invoice_id}", response_model=InvoiceOut)
async def get_invoice(invoice_id: int, user: CurrentUser,
                      service: Annotated[InvoiceService, Depends(get_service)]):
    return await service.get(invoice_id, user)

# main.py — доменная ошибка → HTTP в одном месте
@app.exception_handler(InvoiceNotFound)
async def _(request, exc):
    return JSONResponse({"detail": "Invoice not found"}, status_code=404)
```

### Django: HackSoft Django Styleguide

В Django ORM — **Active Record** (`.save()`, `.objects` встроены в модель), поэтому полный Repository часто лишний.
Прижился упрощённый вариант [Django Styleguide](https://github.com/HackSoftware/Django-Styleguide):

- `services.py` — всё, что **меняет** состояние;
- `selectors.py` — всё, что **читает** (сложные фильтры, `select_related`, отчёты).

```python
# billing/selectors.py
def invoice_get_for_user(*, invoice_id: int, user: User) -> Invoice:
    return get_object_or_404(
        Invoice.objects.select_related("project"),
        id=invoice_id, owner=user,
    )

def invoice_list(*, user: User, status: str | None = None) -> QuerySet[Invoice]:
    qs = Invoice.objects.filter(owner=user).select_related("project")
    return qs.filter(status=status) if status else qs

# billing/services.py
@transaction.atomic
def invoice_create(*, user: User, title: str, amount: Decimal) -> Invoice:
    invoice = Invoice.objects.create(owner=user, title=title, amount=amount)
    transaction.on_commit(lambda: notify_invoice_created.delay(invoice.id))  # Celery после коммита
    return invoice

# billing/api.py (Django Ninja)
@router.get("/{invoice_id}", response=InvoiceOut)
def get_invoice(request, invoice_id: int):
    return invoice_get_for_user(invoice_id=invoice_id, user=request.auth)

@router.post("/", response={201: InvoiceOut})
def create_invoice(request, payload: InvoiceIn):
    return 201, invoice_create(user=request.auth, **payload.dict())
```

Конвенции стайлгайда: keyword-only аргументы (`*`), имена `<entity>_<action>`, `full_clean()` перед сохранением, бизнес-логика не в `save()` и не в сигналах.

## 3. Clean / Hexagonal Architecture (порты и адаптеры)

Ядро (domain) не знает ни о фреймворке, ни о БД, ни о том, как пришёл запрос (HTTP, очередь, CLI).

- **Порт** — интерфейс, объявленный ядром (`typing.Protocol`).
- **Адаптер** — реализация снаружи (`DjangoInvoiceRepo`, `SqlAlchemyInvoiceRepo`, `FakeInvoiceRepo` для тестов).

```python
# domain/ports.py
class InvoiceRepo(Protocol):
    def get_for_owner(self, invoice_id: int, owner_sub: str) -> InvoiceEntity | None: ...
    def save(self, invoice: InvoiceEntity) -> None: ...

# domain/use_cases.py — чистый Python, тестируется без БД
def approve_invoice(repo: InvoiceRepo, invoice_id: int, user: UserContext) -> InvoiceEntity:
    invoice = repo.get_for_owner(invoice_id, user.sub)
    if invoice is None:
        raise InvoiceNotFound
    invoice.approve()            # правило внутри сущности
    repo.save(invoice)
    return invoice
```

Когда брать: сложная доменная логика, много интеграций, реальная миграция между фреймворками
(пример — общий пакет авторизации [auth_core](../../architecture/auth/rbac-auth-core.md) с портом `LocalPermissionProvider`).
Для CRUD — избыточно: много шаблонного кода.

Книга: [Cosmic Python (Architecture Patterns with Python)](https://www.cosmicpython.com/), Percival и Gregory, O'Reilly 2020; онлайн-версия бесплатна.

## Что выбрать

| Где | Рекомендация |
|---|---|
| Весь проект | Модульный монолит по доменам |
| FastAPI | `router` → `service` → `repository` → `models` |
| Django + Ninja | `api.py` → `services.py` + `selectors.py` → `models.py` |
| Сложное ядро / несколько фреймворков | Hexagonal для этого ядра, не для всего проекта |

## Источники

- [HackSoft Django Styleguide](https://github.com/HackSoftware/Django-Styleguide)
- [fastapi-best-practices](https://github.com/zhanymkanov/fastapi-best-practices)
- [Cosmic Python (Architecture Patterns with Python)](https://www.cosmicpython.com/)
- [SQLAlchemy 2.0 — ORM Querying Guide](https://docs.sqlalchemy.org/en/20/orm/queryguide/)
- [Django — `transaction.on_commit`](https://docs.djangoproject.com/en/5.2/topics/db/transactions/#performing-actions-after-commit)
