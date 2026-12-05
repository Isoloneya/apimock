package main

import (
	"cmp"
	"fmt"
	"io"
	"maps"
	"net/http"
	"slices"
	"strconv"
	"strings"
	"sync"
	"time"
)

var buckets = []float64{0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10}

type series struct {
	method string
	route  string
}

type stats struct {
	statuses map[int]uint64
	buckets  []uint64
	count    uint64
	sum      float64
}

type Metrics struct {
	mu     sync.Mutex
	series map[series]*stats
}

func NewMetrics() *Metrics {
	return &Metrics{series: map[series]*stats{}}
}

func (m *Metrics) Observe(method, pattern string, status int, duration time.Duration) {
	key := series{method: method, route: pattern}
	if patternMethod, route, found := strings.Cut(pattern, " "); found {
		key = series{method: patternMethod, route: route}
	}
	if pattern == "" {
		key = series{method: "other", route: "unmatched"}
	}

	m.mu.Lock()
	defer m.mu.Unlock()
	entry, ok := m.series[key]
	if !ok {
		entry = &stats{statuses: map[int]uint64{}, buckets: make([]uint64, len(buckets))}
		m.series[key] = entry
	}
	seconds := duration.Seconds()
	entry.statuses[status]++
	entry.count++
	entry.sum += seconds
	for i, limit := range buckets {
		if seconds <= limit {
			entry.buckets[i]++
		}
	}
}

func (m *Metrics) ServeHTTP(w http.ResponseWriter, _ *http.Request) {
	var out strings.Builder
	m.write(&out)
	w.Header().Set("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
	_, _ = io.WriteString(w, out.String())
}

func (m *Metrics) write(w io.Writer) {
	m.mu.Lock()
	defer m.mu.Unlock()
	keys := slices.SortedFunc(maps.Keys(m.series), func(a, b series) int {
		return cmp.Or(cmp.Compare(a.route, b.route), cmp.Compare(a.method, b.method))
	})

	fmt.Fprintln(w, "# TYPE apimock_requests_total counter")
	for _, key := range keys {
		entry := m.series[key]
		for _, status := range slices.Sorted(maps.Keys(entry.statuses)) {
			fmt.Fprintf(w, "apimock_requests_total{%s,status=\"%d\"} %d\n", key.labels(), status, entry.statuses[status])
		}
	}

	fmt.Fprintln(w, "# TYPE apimock_request_duration_seconds histogram")
	for _, key := range keys {
		entry := m.series[key]
		for i, limit := range buckets {
			fmt.Fprintf(w, "apimock_request_duration_seconds_bucket{%s,le=\"%s\"} %d\n", key.labels(), strconv.FormatFloat(limit, 'g', -1, 64), entry.buckets[i])
		}
		fmt.Fprintf(w, "apimock_request_duration_seconds_bucket{%s,le=\"+Inf\"} %d\n", key.labels(), entry.count)
		fmt.Fprintf(w, "apimock_request_duration_seconds_sum{%s} %g\n", key.labels(), entry.sum)
		fmt.Fprintf(w, "apimock_request_duration_seconds_count{%s} %d\n", key.labels(), entry.count)
	}
}

func (s series) labels() string {
	return fmt.Sprintf("method=%q,route=%q", s.method, s.route)
}
