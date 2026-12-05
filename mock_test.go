package main

import (
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"testing"
)

func write(t *testing.T, path, content string) {
	t.Helper()
	if err := os.WriteFile(path, []byte(content), 0o600); err != nil {
		t.Fatal(err)
	}
}

func get(mock *Mock, path string) *httptest.ResponseRecorder {
	recorder := httptest.NewRecorder()
	mock.ServeHTTP(recorder, httptest.NewRequest(http.MethodGet, path, nil))
	return recorder
}

func TestRoutesAndReload(t *testing.T) {
	path := filepath.Join(t.TempDir(), "mocks.json")
	write(t, path, `{"routes":[{"method":"GET","path":"/users/{id}","body":{"name":"Anna"}}]}`)
	mock, err := NewMock(path)
	if err != nil {
		t.Fatal(err)
	}
	if r := get(mock, "/users/7"); r.Code != 200 || r.Body.String() != `{"name":"Anna"}` {
		t.Fatalf("got %d %s", r.Code, r.Body)
	}

	write(t, path, `broken`)
	if err := mock.Reload(); err == nil {
		t.Fatal("expected error")
	}
	if r := get(mock, "/users/7"); r.Code != 200 {
		t.Fatalf("old config lost: %d", r.Code)
	}

	write(t, path, `{"routes":[{"method":"GET","path":"/down","failRate":1}]}`)
	if err := mock.Reload(); err != nil {
		t.Fatal(err)
	}
	if r := get(mock, "/down"); r.Code != 500 {
		t.Fatalf("got %d", r.Code)
	}
	if r := get(mock, "/users/7"); r.Code != 404 {
		t.Fatalf("got %d", r.Code)
	}
}

func TestInvalidConfig(t *testing.T) {
	for _, config := range []string{
		`{"routes":[{"path":"/a"}]}`,
		`{"routes":[{"method":"GET","path":"/a","status":42}]}`,
		`{"routes":[{"method":"GET","path":"/a","delay":"soon"}]}`,
		`{"routes":[{"method":"GET","path":"/a"},{"method":"GET","path":"/a"}]}`,
	} {
		if _, err := build([]byte(config)); err == nil {
			t.Errorf("accepted %s", config)
		}
	}
}
