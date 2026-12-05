package main

import (
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"log"
	"math/rand/v2"
	"net/http"
	"os"
	"sync/atomic"
	"time"
)

type Route struct {
	Method   string            `json:"method"`
	Path     string            `json:"path"`
	Status   int               `json:"status"`
	Delay    string            `json:"delay"`
	FailRate float64           `json:"failRate"`
	Headers  map[string]string `json:"headers"`
	Body     json.RawMessage   `json:"body"`
}

type Config struct {
	Routes []Route `json:"routes"`
}

type Mock struct {
	path    string
	data    []byte
	handler atomic.Pointer[http.ServeMux]
}

func NewMock(path string) (*Mock, error) {
	mock := &Mock{path: path}
	if err := mock.Reload(); err != nil {
		return nil, err
	}
	return mock, nil
}

func (m *Mock) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	m.handler.Load().ServeHTTP(w, r)
}

func (m *Mock) Reload() error {
	data, err := os.ReadFile(m.path)
	if err != nil {
		return err
	}
	if bytes.Equal(data, m.data) {
		return nil
	}
	m.data = data
	mux, err := build(data)
	if err != nil {
		return fmt.Errorf("%s: %w", m.path, err)
	}
	m.handler.Store(mux)
	log.Printf("config loaded: %s", m.path)
	return nil
}

func (m *Mock) Watch(ctx context.Context, interval time.Duration) {
	ticker := time.NewTicker(interval)
	defer ticker.Stop()
	for {
		select {
		case <-ctx.Done():
			return
		case <-ticker.C:
			if err := m.Reload(); err != nil {
				log.Print(err)
			}
		}
	}
}

func build(data []byte) (mux *http.ServeMux, err error) {
	var config Config
	decoder := json.NewDecoder(bytes.NewReader(data))
	decoder.DisallowUnknownFields()
	if err := decoder.Decode(&config); err != nil {
		return nil, err
	}

	defer func() {
		if reason := recover(); reason != nil {
			mux, err = nil, fmt.Errorf("invalid route: %v", reason)
		}
	}()

	mux = http.NewServeMux()
	for _, route := range config.Routes {
		handler, err := route.handler()
		if err != nil {
			return nil, fmt.Errorf("%s %s: %w", route.Method, route.Path, err)
		}
		mux.Handle(route.Method+" "+route.Path, handler)
	}
	return mux, nil
}

func (route Route) handler() (http.Handler, error) {
	if route.Method == "" || route.Path == "" {
		return nil, fmt.Errorf("method and path are required")
	}
	if route.Status == 0 {
		route.Status = http.StatusOK
	}
	if route.Status < 200 || route.Status > 599 {
		return nil, fmt.Errorf("status must be between 200 and 599")
	}
	if route.FailRate < 0 || route.FailRate > 1 {
		return nil, fmt.Errorf("failRate must be between 0 and 1")
	}
	var delay time.Duration
	if route.Delay != "" {
		parsed, err := time.ParseDuration(route.Delay)
		if err != nil {
			return nil, err
		}
		delay = parsed
	}

	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		select {
		case <-time.After(delay):
		case <-r.Context().Done():
			return
		}
		if rand.Float64() < route.FailRate {
			http.Error(w, "mock failure", http.StatusInternalServerError)
			return
		}
		w.Header().Set("Content-Type", "application/json")
		for name, value := range route.Headers {
			w.Header().Set(name, value)
		}
		w.WriteHeader(route.Status)
		if _, err := w.Write(route.Body); err != nil {
			log.Print(err)
		}
	}), nil
}
