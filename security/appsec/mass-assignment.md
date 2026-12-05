# Mass Assignment и утечка лишних полей (BOPLA)

В OWASP API Top 10 (2023) обе проблемы объединены в **API3: Broken Object Property Level Authorization (BOPLA)**:
контроль доступа не к объекту целиком, а к его **полям**.

- **Mass assignment** — на вход: клиент присылает поле, которое ему нельзя менять.
- **Excessive data exposure** — на выход: сервер отдаёт поле, которое клиенту нельзя видеть.

## Mass assignment: как выглядит атака

```http
PATCH /api/users/me
{"username": "ivan", "is_admin": true, "balance": 1000000}
```

```python
# УЯЗВИМО: весь словарь прямо в ORM
User.objects.filter(id=request.user.id).update(**data)
User.objects.create(**request.data)
for k, v in payload.items(): setattr(user, k, v)
```

Типичные «опасные» поля: `is_admin`, `is_staff`, `role`, `owner_id`, `company_id`, `balance`, `status`, `price`, `email_verified`.

## Защита в Pydantic (FastAPI, Django Ninja)

Входная схема — **белый список** полей. Чего нет в схеме, того нет в данных.

```python
from pydantic import BaseModel, ConfigDict

class UserUpdateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")   # лишнее поле даёт 422
    username: str | None = None
    email: str | None = None

@router.patch("/users/me", response=UserOut)
def update_me(request, payload: UserUpdateIn):
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(request.auth, field, value)
    request.auth.save()
    return request.auth
```

| `extra=` | Что будет с `"is_admin": true` |
|---|---|
| `"ignore"` (по умолчанию в Pydantic 2 и Ninja `Schema` — проверил на Ninja 1.8) | Поле молча отброшено, атака не сработает, но клиент не узнает об ошибке |
| `"forbid"` | 422, тип ошибки `extra_forbidden`, видно и клиенту, и в логах |
| `"allow"` | Поле попадёт в модель, это **опасно** при `**payload.model_dump()` |

Поведение `extra="forbid"` проверено тестом `test_extra_field_forbidden` в
[fastapi_basics](../../web/backend/examples/fastapi_basics/test_app.py) (FastAPI 0.165: ответ 422, `extra_forbidden`).

**Где всё равно ошибаются:**

- одна схема `User` на вход и выход: в неё попадает `is_admin` для ответа, и его же можно прислать;
- `**payload.model_dump()` в `create()` при схеме с `extra="allow"`;
- `owner_id` во входной схеме «для удобства фронта». Владелец берётся из токена (см. [IDOR](idor.md)).

## Django

```python
# УЯЗВИМО: форма примет любое поле модели
class ProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = "__all__"            # или exclude = [...], легко забыть новое поле

# БЕЗОПАСНО: явный белый список
class ProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["first_name", "last_name"]
```

## DRF

```python
class InvoiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Invoice
        fields = ["id", "title", "amount", "status", "owner"]
        read_only_fields = ["id", "status", "owner"]   # можно читать, нельзя писать

# fields = "__all__" плох и для входа, и для выхода
```

Владельца выставлять в `perform_create(self, serializer): serializer.save(owner=self.request.user)`.

## Excessive data exposure: лишнее на выходе

```python
# УЯЗВИМО: отдаём ORM-объект целиком
return JsonResponse(model_to_dict(user))      # password hash, is_staff, last_login...

# БЕЗОПАСНО: явная выходная схема
class UserOut(Schema):
    id: int
    username: str

@router.get("/users/{user_id}", response=UserOut)
def get_user(request, user_id: int): ...
```

- Фильтровать поля на фронте **нельзя**: ответ всё равно виден в DevTools.
- Разные схемы для разных ролей: `UserPublicOut`, `UserSelfOut`, `UserAdminOut`.
- В Rust `#[serde(skip)]`, в Go `json:"-"`: так сделано с `owner_sub` в примерах
  [rust_axum](../../web/backend/examples/rust_axum) и [go_huma](../../web/backend/examples/go_huma).

## Набор схем

| Схема | Поля |
|---|---|
| `XxxCreateIn` | Только то, что клиент вправе задать при создании |
| `XxxUpdatePatch` | Подмножество, всё опционально, `extra="forbid"` |
| `XxxOut` | То, что этот клиент вправе видеть |
| `XxxAdminOut` | Расширенный ответ для админки |

## Источники

- [OWASP API3:2023 Broken Object Property Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa3-broken-object-property-level-authorization/)
- [OWASP Cheat Sheet: Mass Assignment](https://cheatsheetseries.owasp.org/cheatsheets/Mass_Assignment_Cheat_Sheet.html)
- [Pydantic: extra attributes](https://docs.pydantic.dev/latest/concepts/models/#extra-data)
- [DRF — `read_only_fields`](https://www.django-rest-framework.org/api-guide/serializers/#specifying-read-only-fields)
- [Django — ModelForm: selecting the fields to use](https://docs.djangoproject.com/en/5.2/topics/forms/modelforms/#selecting-the-fields-to-use)
