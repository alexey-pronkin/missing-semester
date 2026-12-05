package main

import (
	"crypto/rand"
	"crypto/rsa"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"testing"
	"time"

	"github.com/golang-jwt/jwt/v5"
)

const (
	iss = "https://kc.example.com/realms/acme"
	aud = "billing-api"
)

func setup(t *testing.T) (http.Handler, func(sub, audience string) string) {
	t.Helper()
	priv, err := rsa.GenerateKey(rand.Reader, 2048)
	if err != nil {
		t.Fatal(err)
	}
	store := MemoryStore{
		1: {ID: 1, Title: "Alice", Amount: 10, OwnerSub: "alice"},
		2: {ID: 2, Title: "Bob", Amount: 20, OwnerSub: "bob"},
	}
	h, _ := NewAPI(store, &priv.PublicKey, iss, aud)
	sign := func(sub, audience string) string {
		tok := jwt.NewWithClaims(jwt.SigningMethodRS256, jwt.MapClaims{
			"sub": sub, "iss": iss, "aud": audience,
			"exp": time.Now().Add(time.Minute).Unix(),
		})
		s, err := tok.SignedString(priv)
		if err != nil {
			t.Fatal(err)
		}
		return s
	}
	return h, sign
}

func get(h http.Handler, path, token string) *httptest.ResponseRecorder {
	req := httptest.NewRequest(http.MethodGet, path, nil)
	if token != "" {
		req.Header.Set("Authorization", "Bearer "+token)
	}
	rec := httptest.NewRecorder()
	h.ServeHTTP(rec, req)
	return rec
}

func TestInvoice(t *testing.T) {
	h, sign := setup(t)
	alice := sign("alice", aud)

	cases := []struct {
		name, path, token string
		want              int
	}{
		{"no token", "/invoices/1", "", 401},
		{"wrong audience", "/invoices/1", sign("alice", "mail-api"), 401},
		{"own invoice", "/invoices/1", alice, 200},
		{"foreign invoice (IDOR)", "/invoices/2", alice, 404},
		{"validation: id >= 1", "/invoices/0", alice, 422},
	}
	for _, c := range cases {
		t.Run(c.name, func(t *testing.T) {
			if got := get(h, c.path, c.token).Code; got != c.want {
				t.Fatalf("got %d, want %d", got, c.want)
			}
		})
	}
}

func TestOpenAPI(t *testing.T) {
	h, _ := setup(t)
	rec := get(h, "/openapi.json", "")
	var spec struct {
		Paths map[string]map[string]struct {
			OperationID string `json:"operationId"`
		} `json:"paths"`
	}
	if err := json.Unmarshal(rec.Body.Bytes(), &spec); err != nil {
		t.Fatal(err)
	}
	if got := spec.Paths["/invoices/{id}"]["get"].OperationID; got != "getInvoiceById" {
		t.Fatalf("operationId = %q", got)
	}
}
