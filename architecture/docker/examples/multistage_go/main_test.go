package main

import (
	"io"
	"net/http"
	"net/http/httptest"
	"testing"
)

func get(t *testing.T, url string) (int, string) {
	t.Helper()
	resp, err := http.Get(url)
	if err != nil {
		t.Fatal(err)
	}
	defer resp.Body.Close()
	body, _ := io.ReadAll(resp.Body)
	return resp.StatusCode, string(body)
}

func TestHealthz(t *testing.T) {
	srv := httptest.NewServer(newMux())
	defer srv.Close()

	code, body := get(t, srv.URL+"/healthz")
	if code != http.StatusOK || body != "ok\n" {
		t.Fatalf("got %d %q", code, body)
	}
}

func TestHello(t *testing.T) {
	srv := httptest.NewServer(newMux())
	defer srv.Close()

	code, body := get(t, srv.URL+"/hello/docker")
	if code != http.StatusOK || body != "Hello, docker!\n" {
		t.Fatalf("got %d %q", code, body)
	}
}

// Паттерн "GET /path" из Go 1.22: другие методы получают 405.
func TestMethodNotAllowed(t *testing.T) {
	srv := httptest.NewServer(newMux())
	defer srv.Close()

	resp, err := http.Post(srv.URL+"/healthz", "text/plain", nil)
	if err != nil {
		t.Fatal(err)
	}
	resp.Body.Close()
	if resp.StatusCode != http.StatusMethodNotAllowed {
		t.Fatalf("got %d", resp.StatusCode)
	}
}
