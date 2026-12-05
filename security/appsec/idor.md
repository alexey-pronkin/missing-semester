# IDOR / BOLA: небезопасная прямая ссылка на объект

**IDOR** (Insecure Direct Object Reference) — уязвимость контроля доступа: подставил другой идентификатор (`id`, номер заказа, имя файла)
и получил, изменил или удалил **чужой** объект.
В OWASP API Top 10 (2023) это **API1: Broken Object Level Authorization (BOLA)**, первое место.

Корень проблемы — путают два понятия:

- **аутентификация** (authN): кто ты, токен валиден;
- **авторизация** (authZ): можно ли тебе **этот конкретный** объект.

Сервер проверил первое и забыл второе.

## Как выглядит

```text
GET /api/invoices/105   -> мой счёт
GET /api/invoices/106   -> чужой счёт, сервер его отдал
```

## Виды

| Вид | Пример |
|---|---|
| Горизонтальный | Обычный пользователь читает профиль или чек другого обычного пользователя |
| Вертикальный | Обычный пользователь через подмену `id` вызывает объект или действие админа (доступ к функции целиком — это уже API5:2023 BFLA) |
| В пути | `/invoices/{id}` |
| В query | `/reports?account_id=42` |
| В теле | `POST /orders {"user_id": 7, "company_id": 3}`: создать заказ от имени чужой компании |
| Косвенный | `/files/download?path=../../other_user/doc.pdf`, экспорт с чужим `report_id` |
| Через вложенные ресурсы | `/projects/1/invoices/999`: проект свой, а счёт 999 из чужого проекта |

## Уязвимый и безопасный код

### Django Ninja

```python
# УЯЗВИМО: ищем только по id
@router.get("/invoices/{invoice_id}", response=InvoiceOut)
def get_invoice(request, invoice_id: int):
    return get_object_or_404(Invoice, id=invoice_id)

# БЕЗОПАСНО: id + владелец из проверенного токена
@router.get("/invoices/{invoice_id}", response=InvoiceOut)
def get_invoice(request, invoice_id: int):
    return get_object_or_404(Invoice, id=invoice_id, owner_sub=request.auth.sub)

# Вложенный ресурс: проверить связь с родителем
@router.get("/projects/{project_id}/invoices/{invoice_id}", response=InvoiceOut)
def get_project_invoice(request, project_id: int, invoice_id: int):
    return get_object_or_404(
        Invoice,
        id=invoice_id,
        project_id=project_id,
        project__members__user_sub=request.auth.sub,
    )
```

### FastAPI + SQLAlchemy 2.0

```python
# УЯЗВИМО
invoice = await session.get(Invoice, invoice_id)

# БЕЗОПАСНО
invoice = await session.scalar(
    select(Invoice).where(Invoice.id == invoice_id, Invoice.owner_sub == user.sub)
)
if invoice is None:
    raise HTTPException(404, "Not found")
```

### DRF

```python
class InvoiceViewSet(viewsets.ModelViewSet):
    serializer_class = InvoiceSerializer

    # УЯЗВИМО: queryset = Invoice.objects.all()
    def get_queryset(self):                          # БЕЗОПАСНО: базовый queryset уже отфильтрован
        return Invoice.objects.filter(owner=self.request.user)

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)     # владелец не из тела
```

`get_queryset` в DRF фильтрует и `list`, и `retrieve`, и `update`, и `destroy`, поэтому это лучшее место для фильтра.

## Как защищаться

1. **Каждый запрос к БД фильтровать по владельцу, организации или тенанту.** Лучше в одном месте:
   selector или repository (`invoice_get_for_user(...)`), базовый `get_queryset`, менеджер модели
   `Invoice.objects.for_user(user)`.
2. **Владельца брать только из токена.** `request.auth.sub`, а не `payload.user_id`.
   Поля `owner_id` и `company_id` не должны быть во входной схеме (см. [mass assignment](mass-assignment.md)).
3. **Права на уровне объекта.** Если правило сложнее, чем «владелец» (роль в проекте, отдел, статус документа),
   нужно передать объект или его атрибуты в проверку прав до ответа:

   ```python
   invoice = invoice_get(invoice_id=invoice_id)        # ещё не отдаём
   if not checker.can(user, f"project:{invoice.project_id}", "invoices", "read"):
       raise HttpError(404, "Not found")                # или 403, см. ниже
   return invoice
   ```

   Ролевая модель на Casbin с ролями из токена и локальной БД описана в [auth_core](../../architecture/auth/rbac-auth-core.md).
4. **Мультитенантность.** Фильтр `tenant_id` вешать глобально: Postgres Row-Level Security
   (`CREATE POLICY ... USING (tenant_id = current_setting('app.tenant_id')::int)`, есть с PostgreSQL 9.5),
   базовый менеджер, middleware с `contextvars`.

### UUID — не защита

UUIDv4 вместо `1, 2, 3` мешает **перебору**, но не заменяет проверку прав:
UUID утекают через логи, ссылки, письма, `Referer`, историю браузера. Это defense in depth, а не фикс.

## 403 или 404?

| Ответ | Когда |
|---|---|
| **404 Not Found** | По умолчанию для чужих объектов: атакующий не узнаёт, существует ли запись. Получается само, если фильтровать queryset |
| **403 Forbidden** | Существование объекта не секрет (например, объект в общем списке, но редактировать нельзя), или нужно объяснить пользователю причину |

Главное — единообразие: если для чужих объектов возвращается 403, а для несуществующих 404, по этой разнице можно перечислять существующие `id`.

## Тест

Паттерн «два пользователя»: на каждую ручку с идентификатором.

```python
@pytest.mark.parametrize("method,url", [
    ("get", "/api/invoices/{id}"),
    ("patch", "/api/invoices/{id}"),
    ("delete", "/api/invoices/{id}"),
    ("get", "/api/invoices/{id}/pdf"),
])
def test_cannot_touch_foreign_invoice(client_alice, invoice_of_bob, method, url):
    response = getattr(client_alice, method)(url.format(id=invoice_of_bob.id))
    assert response.status_code == 404
```

Рабочие проверенные тесты (уязвимая ручка отдаёт чужой счёт, безопасная возвращает 404):
[fastapi_basics/test_app.py](../../web/backend/examples/fastapi_basics/test_app.py),
`test_idor_unsafe_endpoint_leaks_foreign_invoice` и `test_idor_safe_endpoint_returns_404`.
Те же проверки на Go и Rust: [go_huma](../../web/backend/examples/go_huma), [rust_axum](../../web/backend/examples/rust_axum).

## Источники

- [OWASP API1:2023 Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/)
- [OWASP Cheat Sheet: IDOR Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Insecure_Direct_Object_Reference_Prevention_Cheat_Sheet.html)
- [OWASP API5:2023 Broken Function Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa5-broken-function-level-authorization/)
- [PostgreSQL — Row Security Policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html)
