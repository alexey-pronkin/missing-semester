// GET /invoices/{id}: JWT -> защита от IDOR -> OpenAPI для Orval.
// Аналог FastAPI-эндпоинта на Go: Huma (схемы и OpenAPI) + chi (роутер).
//
//	go run .                  # http://localhost:8080/docs и /openapi.json
//	go test ./...
package main

import (
	"context"
	"errors"
	"log"
	"net/http"
	"strings"

	"github.com/danielgtaylor/huma/v2"
	"github.com/danielgtaylor/huma/v2/adapters/humachi"
	"github.com/go-chi/chi/v5"
	"github.com/golang-jwt/jwt/v5"
)

// ---------- домен ----------

type Invoice struct {
	ID       int     `json:"id"`
	Title    string  `json:"title"`
	Amount   float64 `json:"amount"`
	OwnerSub string  `json:"-"`
}

var ErrNotFound = errors.New("not found")

// InvoiceStore — "порт". В проде: реализация на pgx/sqlc, в тестах — in-memory.
type InvoiceStore interface {
	// Фильтр по владельцу внутри запроса: SELECT ... WHERE id = $1 AND owner_sub = $2
	GetForOwner(ctx context.Context, id int, ownerSub string) (Invoice, error)
}

type MemoryStore map[int]Invoice

func (m MemoryStore) GetForOwner(_ context.Context, id int, owner string) (Invoice, error) {
	inv, ok := m[id]
	if !ok || inv.OwnerSub != owner {
		return Invoice{}, ErrNotFound // чужой = несуществующий -> 404
	}
	return inv, nil
}

// ---------- auth (аналог Depends(get_current_user)) ----------

type ctxKey struct{}

// Middleware Huma: проверяет Bearer JWT и кладёт sub в контекст.
func JWTMiddleware(api huma.API, key any, issuer, audience string) func(huma.Context, func(huma.Context)) {
	parser := jwt.NewParser(
		jwt.WithValidMethods([]string{"RS256"}), // белый список алгоритмов
		jwt.WithIssuer(issuer),
		jwt.WithAudience(audience),
		jwt.WithExpirationRequired(),
	)
	return func(ctx huma.Context, next func(huma.Context)) {
		// Проверяем только операции, где объявлен security
		if len(ctx.Operation().Security) == 0 {
			next(ctx)
			return
		}
		raw, ok := strings.CutPrefix(ctx.Header("Authorization"), "Bearer ")
		if !ok {
			huma.WriteErr(api, ctx, http.StatusUnauthorized, "missing token")
			return
		}
		token, err := parser.Parse(raw, func(*jwt.Token) (any, error) { return key, nil })
		if err != nil {
			huma.WriteErr(api, ctx, http.StatusUnauthorized, "invalid token")
			return
		}
		sub, _ := token.Claims.GetSubject()
		next(huma.WithValue(ctx, ctxKey{}, sub))
	}
}

func userSub(ctx context.Context) string {
	sub, _ := ctx.Value(ctxKey{}).(string)
	return sub
}

// ---------- транспорт ----------

type GetInvoiceInput struct {
	ID int `path:"id" minimum:"1" doc:"ID счёта"`
}

type GetInvoiceOutput struct {
	Body Invoice
}

func NewAPI(store InvoiceStore, key any, issuer, audience string) (http.Handler, huma.API) {
	router := chi.NewMux()
	cfg := huma.DefaultConfig("Billing API", "1.0.0")
	cfg.Components.SecuritySchemes = map[string]*huma.SecurityScheme{
		"bearer": {Type: "http", Scheme: "bearer", BearerFormat: "JWT"},
	}
	api := humachi.New(router, cfg)
	api.UseMiddleware(JWTMiddleware(api, key, issuer, audience))

	huma.Register(api, huma.Operation{
		OperationID: "getInvoiceById", // -> useGetInvoiceById в Orval
		Method:      http.MethodGet,
		Path:        "/invoices/{id}",
		Tags:        []string{"invoices"},
		Security:    []map[string][]string{{"bearer": {}}},
		Errors:      []int{http.StatusUnauthorized, http.StatusNotFound},
	}, func(ctx context.Context, in *GetInvoiceInput) (*GetInvoiceOutput, error) {
		inv, err := store.GetForOwner(ctx, in.ID, userSub(ctx))
		if errors.Is(err, ErrNotFound) {
			return nil, huma.Error404NotFound("invoice not found")
		}
		if err != nil {
			return nil, err // -> 500, ошибка залогируется
		}
		return &GetInvoiceOutput{Body: inv}, nil
	})
	return router, api
}

func main() {
	store := MemoryStore{1: {ID: 1, Title: "Hosting", Amount: 10, OwnerSub: "alice"}}
	// В проде ключ берут из JWKS Keycloak (например, github.com/MicahParks/keyfunc).
	handler, _ := NewAPI(store, nil, "https://kc.example.com/realms/acme", "billing-api")
	log.Println("listening on :8080, docs: http://localhost:8080/docs")
	log.Fatal(http.ListenAndServe(":8080", handler))
}
