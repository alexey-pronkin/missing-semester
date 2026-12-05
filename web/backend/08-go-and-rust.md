# Backend на Go и Rust: замены для FastAPI / Django

Примеры собраны и протестированы:
[examples/go_huma](examples/go_huma) (Go 1.27, Huma 2.41, golang-jwt v5) и
[examples/rust_axum](examples/rust_axum) (Rust edition 2024, Axum 0.8, Utoipa 6, jsonwebtoken 12).

## Карта замен

| Задача | Python | Go | Rust |
|---|---|---|---|
| Веб-фреймворк | FastAPI, Django Ninja | `net/http` (с Go 1.22 `ServeMux` понимает `GET /items/{id}` и `r.PathValue("id")`), Chi, Echo, Gin, Fiber | **Axum**, Actix-web |
| OpenAPI из кода | встроено | **Huma** (ближе всего к FastAPI), swaggo (из комментариев) | **Utoipa** (макросы) |
| Валидация / сериализация | Pydantic | `encoding/json` + теги, `go-playground/validator`, Huma | **Serde** + `validator`/`garde` |
| БД | Django ORM, SQLAlchemy | **sqlc** (Go-код из SQL), pgx, GORM | **SQLx** (SQL проверяется при компиляции), SeaORM, Diesel |
| Миграции | Django / Alembic | goose, golang-migrate, atlas | `sqlx migrate`, refinery |
| JWT | PyJWT | `golang-jwt/jwt/v5` + `MicahParks/keyfunc` (JWKS) | `jsonwebtoken` |
| RBAC | pycasbin | **Casbin** (оригинал на Go) | `casbin-rs` |
| Асинхронность | asyncio | горутины, `async` не нужен | Tokio, `async/await` |
| DI | `Depends` | явная передача в конструкторы (`NewService(repo)`), wire / fx | экстракторы Axum + `State` |
| Тесты HTTP | TestClient | `httptest` | `tower::ServiceExt::oneshot` |

Файлы `model.conf` и политики Casbin переносятся между Python, Go и Rust без изменений
(см. [auth_core](../../architecture/auth/rbac-auth-core.md)).

## Go

Прагматичный язык для облачных сервисов. Синтаксис осваивается за 1–2 недели после Python.

- **Меньше магии.** Хендлер — обычная функция, ошибки — значения (`if err != nil`), нет исключений и декораторов.
- **Huma** ≈ FastAPI: входные и выходные структуры с тегами → валидация + OpenAPI 3.1 + `/docs`.
  Ошибки — в формате RFC 9457 Problem Details.
- **sqlc вместо ORM.** Пишешь SQL в `.sql`, генерируется типобезопасный Go-код. N+1 не возникает: все запросы на виду.
- **Плюсы:** один статический бинарник, сборка за секунды, небольшой RSS (порядка десятков МБ у простого сервиса — мерить на своём), тысячи соединений на горутинах.
- **Минусы:** многословность, простая система типов (нет sum types / enum с данными).

### Пример: `GET /invoices/{id}` (сокращено, полностью — [main.go](examples/go_huma/main.go))

```go
type GetInvoiceInput struct {
    ID int `path:"id" minimum:"1" doc:"ID счёта"`   // валидация -> 422
}
type GetInvoiceOutput struct{ Body Invoice }

api.UseMiddleware(JWTMiddleware(api, key, issuer, audience)) // аналог Depends(get_current_user)

huma.Register(api, huma.Operation{
    OperationID: "getInvoiceById",          // -> useGetInvoiceById в Orval
    Method:      http.MethodGet,
    Path:        "/invoices/{id}",
    Tags:        []string{"invoices"},
    Security:    []map[string][]string{{"bearer": {}}},
}, func(ctx context.Context, in *GetInvoiceInput) (*GetInvoiceOutput, error) {
    inv, err := store.GetForOwner(ctx, in.ID, userSub(ctx)) // WHERE id=$1 AND owner_sub=$2
    if errors.Is(err, ErrNotFound) {
        return nil, huma.Error404NotFound("invoice not found") // чужой = несуществующий
    }
    if err != nil {
        return nil, err
    }
    return &GetInvoiceOutput{Body: inv}, nil
})
```

JWT-парсер с белым списком алгоритмов и проверкой `iss`/`aud`:

```go
parser := jwt.NewParser(
    jwt.WithValidMethods([]string{"RS256"}),
    jwt.WithIssuer(issuer),
    jwt.WithAudience(audience),
    jwt.WithExpirationRequired(),
)
```

sqlc вместо ручного `QueryRow`:

```sql
-- queries.sql
-- name: GetInvoiceForOwner :one
SELECT id, title, amount FROM invoices WHERE id = $1 AND owner_sub = $2;
```

```go
inv, err := q.GetInvoiceForOwner(ctx, db.GetInvoiceForOwnerParams{ID: id, OwnerSub: sub})
```

## Rust

Максимальная производительность и строгие гарантии компилятора.

- **Axum-экстракторы ≈ `Depends`.** Аргументы хендлера (`State`, `Path`, `Json`, свой `CurrentUser`) парсятся до входа
  в функцию; невалидный JWT → 401 автоматически.
- **Serde** — сериализация без рантайм-рефлексии (код генерируется макросом `derive`); `#[serde(skip)]` прячет поле из ответа.
- **SQLx `query_as!`** при `cargo build` проверяет SQL против реальной БД (`DATABASE_URL`) или офлайн-кеша
  (`cargo sqlx prepare`). Переименовали колонку — проект не соберётся.
- **Плюсы:** скорость уровня C++, минимум памяти, `Option`/`Result` вместо `None`-ошибок в рантайме.
- **Минусы:** ownership/lifetimes, медленная компиляция, высокий порог входа.

### Пример (сокращено, полностью — [lib.rs](examples/rust_axum/src/lib.rs))

```rust
// Экстрактор пользователя = Depends(get_current_user)
// axum 0.8: #[async_trait] больше не нужен — трейт использует нативный async fn
impl<S> FromRequestParts<S> for CurrentUser
where
    Arc<AuthConfig>: FromRef<S>,
    S: Send + Sync,
{
    type Rejection = StatusCode;

    async fn from_request_parts(parts: &mut Parts, state: &S) -> Result<Self, Self::Rejection> {
        let auth = Arc::<AuthConfig>::from_ref(state);
        let token = parts.headers.get(AUTHORIZATION)
            .and_then(|v| v.to_str().ok())
            .and_then(|v| v.strip_prefix("Bearer "))
            .ok_or(StatusCode::UNAUTHORIZED)?;
        let data = decode::<Claims>(token, &auth.key, &auth.validation)   // RS256, iss, aud
            .map_err(|_| StatusCode::UNAUTHORIZED)?;
        Ok(CurrentUser { sub: data.claims.sub })
    }
}

#[utoipa::path(
    get, path = "/invoices/{id}", operation_id = "getInvoiceById", tag = "invoices",
    params(("id" = i32, Path, description = "ID счёта")),
    responses((status = 200, body = InvoiceOut), (status = 401), (status = 404)),
    security(("bearer_auth" = []))
)]
pub async fn get_invoice(
    State(state): State<AppState>,
    user: CurrentUser,
    Path(id): Path<i32>,
) -> Result<Json<InvoiceOut>, StatusCode> {
    state.store.get_for_owner(id, &user.sub).map(Json).ok_or(StatusCode::NOT_FOUND)
}

// axum 0.8: путь пишется "/invoices/{id}"; старый ":id" вызывает панику при сборке роутера
Router::new().route("/invoices/{id}", get(get_invoice)).with_state(state)
```

С реальной БД через SQLx:

```rust
let invoice = sqlx::query_as!(
    InvoiceOut,
    r#"SELECT id, title, amount::float8 AS "amount!", owner_sub
       FROM invoices WHERE id = $1 AND owner_sub = $2"#,
    id, user.sub
)
.fetch_optional(&pool)
.await
.map_err(|_| StatusCode::INTERNAL_SERVER_ERROR)?;
```

> Если `amount` в БД `NUMERIC`, а в структуре `f64`, `query_as!` не скомпилируется.
> Либо приводить в SQL (`::float8`), либо (правильнее для денег) использовать `rust_decimal::Decimal`.

## Ощущения

- **Go** — «быстрый и строгий Python без магии»: мало борьбы с компилятором, быстро пишешь логику.
- **Rust** — «TypeScript на максималках»: дольше проектируешь типы, зато скомпилировалось — значит почти наверняка работает.

| Выбрать | Когда |
|---|---|
| Go | Быстро переписать тяжёлые микросервисы, легко нанимать, нужен кратный прирост к Python (сколько именно — мерить на своей нагрузке) |
| Rust | Шлюзы, парсеры, движки, высокие нагрузки, важна каждая миллисекунда и память |
| Python | Бизнес-логика меняется каждую неделю, ML рядом, скорость разработки важнее скорости работы |

## Источники

- [Go 1.22 — routing enhancements](https://go.dev/blog/routing-enhancements)
- [Huma](https://huma.rocks/), [Huma — errors (RFC 9457)](https://huma.rocks/features/response-errors/)
- [golang-jwt/jwt v5](https://pkg.go.dev/github.com/golang-jwt/jwt/v5), [sqlc](https://docs.sqlc.dev/)
- [Axum 0.8 announcement](https://tokio.rs/blog/2025-01-01-announcing-axum-0-8-0)
- [Utoipa](https://docs.rs/utoipa/latest/utoipa/), [SQLx — compile-time checks](https://docs.rs/sqlx/latest/sqlx/macro.query_as.html)
- [Casbin](https://casbin.org/)
