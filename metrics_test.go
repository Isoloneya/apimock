package main

import (
	"net/http"
	"net/http/httptest"
	"path/filepath"
	"strings"
	"testing"
)

func TestMetricsGroupByRoute(t *testing.T) {
	path := filepath.Join(t.TempDir(), "mocks.json")
	write(t, path, `{"routes":[{"method":"GET","path":"/users/{id}"}]}`)
	mock, err := NewMock(path)
	if err != nil {
		t.Fatal(err)
	}
	handler := newHandler(mock, NewMetrics())

	call := func(path string) string {
		recorder := httptest.NewRecorder()
		handler.ServeHTTP(recorder, httptest.NewRequest(http.MethodGet, path, nil))
		return recorder.Body.String()
	}
	call("/users/1")
	call("/users/2")
	call("/nope")

	body := call("/metrics")
	for _, line := range []string{
		`apimock_requests_total{method="GET",route="/users/{id}",status="200"} 2`,
		`apimock_requests_total{method="other",route="unmatched",status="404"} 1`,
		`apimock_request_duration_seconds_count{method="GET",route="/users/{id}"} 2`,
		`apimock_request_duration_seconds_bucket{method="GET",route="/users/{id}",le="+Inf"} 2`,
	} {
		if !strings.Contains(body, line) {
			t.Errorf("missing %s in:\n%s", line, body)
		}
	}
	if strings.Contains(body, `route="/metrics"`) {
		t.Error("scrapes must not be counted")
	}
}
