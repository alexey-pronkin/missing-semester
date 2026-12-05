# go_huma

`GET /invoices/{id}` на Go: Huma + chi, JWT (RS256, iss, aud), защита от IDOR, OpenAPI с `operationId`.

```bash
go test ./...   # тесты генерируют RSA-ключ и подписывают токены сами
go run .        # http://localhost:8080/docs
```
