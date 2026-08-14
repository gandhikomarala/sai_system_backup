package mlflow

import (
"bytes"
"encoding/json"
"fmt"
"io"
"math"
"net/http"
"sort"
"strconv"
"strings"
"time"

"eval-harness/pkg/harness"
)

type Client struct {
baseURL    string
httpClient *http.Client
}

func NewClient(url string) *Client {
return &Client{
baseURL:    strings.TrimRight(url, "/"),
httpClient: &http.Client{Timeout: 30 * time.Second},
}
}

type Metric struct {
Key       string  `json:"key"`
Value     float64 `json:"value"`
Timestamp int64   `json:"timestamp"`
Step      int64   `json:"step"`
}

type Param struct {
Key   string `json:"key"`
Value string `json:"value"`
}

type Tag struct {
Key   string `json:"key"`
Value string `json:"value"`
}

type logBatchRequest struct {
RunID   string   `json:"run_id"`
Metrics []Metric `json:"metrics"`
Params  []Param  `json:"params"`
Tags    []Tag    `json:"tags"`
}

func (c *Client) LogRun(req harness.EvalRequest) error {
tsMs := normalizeTimestamp(req.Timestamp)

// Preserve every metadata field as an MLflow tag, including keys with
// internal ("_") prefixes; nothing is dropped or overwritten.
tags := make([]Tag, 0, len(req.Metadata))
for k, v := range req.Metadata {
if k == "" {
continue
}
tags = append(tags, Tag{Key: k, Value: v})
}
sort.Slice(tags, func(i, j int) bool { return tags[i].Key < tags[j].Key })

metrics := make([]Metric, 0, len(req.Metrics))
for k, v := range req.Metrics {
metrics = append(metrics, Metric{Key: k, Value: v, Timestamp: tsMs, Step: 0})
}
sort.Slice(metrics, func(i, j int) bool { return metrics[i].Key < metrics[j].Key })

params := make([]Param, 0)

payload := logBatchRequest{
RunID:   req.RunID,
Metrics: metrics,
Params:  params,
Tags:    tags,
}

data, err := json.Marshal(payload)
if err != nil {
return fmt.Errorf("failed to marshal payload: %w", err)
}

url := fmt.Sprintf("%s/api/2.0/mlflow/runs/log-batch", c.baseURL)
httpReq, err := http.NewRequest(http.MethodPost, url, bytes.NewReader(data))
if err != nil {
return fmt.Errorf("failed to create request: %w", err)
}
httpReq.Header.Set("Content-Type", "application/json")

resp, err := c.httpClient.Do(httpReq)
if err != nil {
return fmt.Errorf("http error: %w", err)
}
defer resp.Body.Close()

body, _ := io.ReadAll(resp.Body)
if resp.StatusCode >= 400 {
return fmt.Errorf("mlflow api rejected request with status %d: %s", resp.StatusCode, strings.TrimSpace(string(body)))
}
return nil
}

// normalizeTimestamp converts legacy timestamps (seconds, fractional seconds,
// milliseconds or strings) into unix milliseconds. Timestamps are mandatory,
// so unparseable values fall back to the current time.
func normalizeTimestamp(v interface{}) int64 {
now := time.Now().UnixMilli()

toMillis := func(f float64) int64 {
if f <= 0 {
return now
}
if f < 1e12 {
return int64(math.Round(f * 1000))
}
return int64(math.Round(f))
}

switch t := v.(type) {
case nil:
return now
case float64:
return toMillis(t)
case float32:
return toMillis(float64(t))
case int:
return toMillis(float64(t))
case int64:
return toMillis(float64(t))
case json.Number:
if f, err := t.Float64(); err == nil {
return toMillis(f)
}
return now
case string:
s := strings.TrimSpace(t)
if s == "" {
return now
}
if f, err := strconv.ParseFloat(s, 64); err == nil {
return toMillis(f)
}
for _, layout := range []string{time.RFC3339Nano, time.RFC3339, "2006-01-02T15:04:05", "2006-01-02 15:04:05"} {
if parsed, err := time.Parse(layout, s); err == nil {
return parsed.UnixMilli()
}
}
return now
default:
return now
}
}
