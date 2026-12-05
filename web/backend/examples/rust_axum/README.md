# rust_axum

`GET /invoices/{id}` на Rust: Axum 0.8 (экстрактор `CurrentUser` ~ `Depends`), jsonwebtoken (RS256, iss, aud),
Utoipa (`/openapi.json`), защита от IDOR. Хранилище in-memory, вариант на SQLx — в заметке.

```bash
cargo test
KEYCLOAK_PUBLIC_KEY_PEM=realm.pem cargo run   # http://localhost:8080/openapi.json
```
