# Dependency Injection: FastAPI vs Django

Проверено запуском примеров ([examples/fastapi_basics](examples/fastapi_basics)) на FastAPI 0.165 и Django 5.2 / Ninja 1.8.

## Идея

**DI (внедрение зависимостей)** — объект не создаёт свои зависимости сам, а получает их снаружи.
В веб-фреймворке это значит: хендлер объявляет «мне нужен текущий пользователь и сессия БД», а фреймворк сам их создаёт, передаёт и закрывает.

Зачем:

- **Меньше дублирования** — проверка токена, пагинация, сессия БД пишутся один раз.
- **Чистые хендлеры** — только бизнес-логика, подготовкой занимается фреймворк.
- **Простые тесты** — зависимость подменяется (`app.dependency_overrides`) без моков и патчей.
- **Управление ресурсами** — `yield`-зависимости открывают и гарантированно закрывают соединения.

## FastAPI: `Depends`

### Базовый пример (современный стиль через `Annotated`)

`Annotated[..., Depends(...)]` поддерживается с FastAPI 0.95.0 (март 2023); документация с тех пор рекомендует его вместо `= Depends(...)` в значении по умолчанию.

```python
from typing import Annotated
from fastapi import Depends, FastAPI

app = FastAPI()

def get_current_user(token: str | None = None) -> str:
    return f"user:{token}" if token else "guest"

CurrentUser = Annotated[str, Depends(get_current_user)]  # алиас — переиспользуем везде

@app.get("/profile")
def read_profile(user: CurrentUser):
    return {"user": user}
```

### Зависимость с `yield`: setup → хендлер → teardown

```python
def get_db():
    db = SessionLocal()
    try:
        yield db          # хендлер получает db
    finally:
        db.close()        # выполнится даже при исключении в хендлере

DB = Annotated[Session, Depends(get_db)]
```

Момент, когда выполняется код после `yield`, менялся между версиями:

| Версия FastAPI | Teardown после `yield` |
|---|---|
| < 0.106 | после отправки ответа |
| 0.106–0.117 | до отправки ответа |
| ≥ 0.118 | снова после отправки ответа (по умолчанию) |
| ≥ 0.121 | выбирается явно: `Depends(get_db, scope="function")` — до ответа, `scope="request"` (по умолчанию) — после |

`scope="function"` нужен, если ресурс (сессия БД, блокировка) не должен жить, пока ответ уходит клиенту.

### Фабрика зависимостей (параметризованная зависимость)

```python
def require_roles(*roles: str):
    def checker(user: CurrentUser) -> User:
        if not user.roles & set(roles):
            raise HTTPException(403, "Not enough permissions")
        return user
    return checker

@app.get("/admin/stats")
def stats(user: Annotated[User, Depends(require_roles("admin"))]): ...
```

### Под-зависимости и кеш

- Зависимости образуют **граф**: `require_roles` → `get_current_user` → `HTTPBearer`.
- В рамках **одного запроса** результат зависимости кешируется: если `get_current_user` нужен трём зависимостям, он вызовется один раз. Отключить: `Depends(fn, use_cache=False)`.
- Зависимость можно повесить на весь роутер, если её результат не нужен в аргументах:
  `APIRouter(dependencies=[Depends(verify_api_key)])`.

### Подмена в тестах

```python
app.dependency_overrides[get_current_user] = lambda: User(sub="test", roles={"admin"})
client.get("/admin/stats")        # пройдёт без токена
app.dependency_overrides.clear()  # не забыть (удобно в autouse-фикстуре)
```

## Django: встроенного DI нет

В классическом Django нет механизма уровня `Depends`. Задачи DI решаются так:

| Задача | Как в Django |
|---|---|
| Текущий пользователь | `AuthenticationMiddleware` кладёт `request.user` |
| Проверка доступа | `@login_required`, `@permission_required`, `LoginRequiredMixin` |
| Сессия БД | Не нужна: ORM сам держит соединение на поток/запрос (`CONN_MAX_AGE`) |
| Подмена в тестах | `unittest.mock.patch`, `override_settings`, `as_view(attr=...)` |
| Сервисы | Явная передача аргументов в `services.py` |

### CBV: зависимость как атрибут класса

```python
class InvoiceView(View):
    notifier: Notifier = EmailNotifier()   # зависимость по умолчанию

    def post(self, request):
        self.notifier.send(...)

# в тестах (as_view принимает только существующие атрибуты класса):
view = InvoiceView.as_view(notifier=FakeNotifier())
```

### Сервисный слой с явными зависимостями (самый практичный вариант)

```python
# services.py
def create_invoice(*, user: User, data: InvoiceIn, notifier: Notifier = default_notifier) -> Invoice:
    invoice = Invoice.objects.create(owner=user, **data.dict())
    notifier.send(user.email, f"Invoice {invoice.id} created")
    return invoice
```

### Django Ninja

В Ninja **нет** `Depends` (проверил на Ninja 1.8: в пакете `ninja` такого имени нет). Вместо него:

- `auth=` — классы `HttpBearer`, `APIKeyHeader`, `django_auth`: результат попадает в `request.auth`;
- схемы-параметры: `filters: Query[FilterSchema]` — аналог зависимости «параметры фильтрации»;
- сервисный слой с явными аргументами, как выше.

### Библиотеки-контейнеры

Если нужен полноценный контейнер с автоматическим разрешением графа (как Spring):

- **dependency-injector** — контейнеры, провайдеры, `@inject`; есть пример интеграции с Django.
- **Dishka** — современный контейнер со scope (APP / REQUEST), готовые интеграции для FastAPI, Litestar, aiohttp и др. (список интеграций — в документации).
- **punq** — минималистичный контейнер.

Для большинства Django-проектов хватает сервисного слоя с явными аргументами; контейнер — когда сервисов десятки и граф зависимостей реально сложный.

## Сравнение

| Задача | FastAPI | Django (из коробки) |
|---|---|---|
| Пользователь | `Depends(get_current_user)` | `request.user` (middleware) |
| Сессия БД | `Depends(get_db)` с `yield` | ORM-соединение на запрос |
| Подмена в тестах | `app.dependency_overrides` | `mock.patch`, `as_view(...)` |
| Бизнес-сервисы | Через `Depends` в сигнатуре | Атрибуты CBV, аргументы функций, контейнер |

## Источники

- [FastAPI — Dependencies](https://fastapi.tiangolo.com/tutorial/dependencies/)
- [FastAPI — Testing Dependencies with Overrides](https://fastapi.tiangolo.com/advanced/testing-dependencies/)
- [FastAPI — Advanced Dependencies (история `yield`, `scope`)](https://fastapi.tiangolo.com/advanced/advanced-dependencies/)
- [Django — `View.as_view()`](https://docs.djangoproject.com/en/5.2/ref/class-based-views/base/#django.views.generic.base.View.as_view)
- [Dishka](https://dishka.readthedocs.io/), [dependency-injector](https://python-dependency-injector.ets-labs.org/)
