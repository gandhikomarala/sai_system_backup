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

// logBatchRequest is the body of POST /api/2.0/mlflow/runs/log-batch.
// metrics, params and tags are always emitted as JSON arrays.
type logBatchRequest struct {
RunID   string   `json:"run_id"`
Metrics []Metric `json:"metrics"`
Params  []Param  `json:"params"`
Tags    []Tag    `json:"tags"`
}

// normalizeTimestampMs converts legacy timestamps (epoch seconds, fractional
// seconds, epoch millis or string form) into mandatory epoch milliseconds.
func normalizeTimestampMs(raw interface{}) int64 {
convert := func(v float64) int64 {
if v <= 0 {
return 0
}
if v >= 1e12 {
return int64(math.Round(v))
}
return int64(math.Round(v * 1000))
}

var ms int64
switch v := raw.(type) {
case float64:
ms = convert(v)
case float32:
ms = convert(float64(v))
case int:
ms = convert(float64(v))
case int64:
ms = convert(float64(v))
case json.Number:
if f, err := v.Float64(); err == nil {
ms = convert(f)
}
case string:
s := strings.TrimSpace(v)
if f, err := strconv.ParseFloat(s, 64); err == nil {
ms = convert(f)
} else if t, err := time.Parse(time.RFC3339Nano, s); err == nil {
ms = t.UnixMilli()
}
}
if ms <= 0 {
ms = time.Now().UnixMilli()
}
return ms
}

// LogRun translates a legacy evaluation request into one MLflow 2.0 batch call.
// Every metadata field is preserved as a tag, including internal "_"-prefixed
// fields; nothing is dropped or overwritten.
func (c *Client) LogRun(req harness.EvalRequest) error {
if req.RunID == "" {
return fmt.Errorf("missing run_id")
}

tsMs := normalizeTimestampMs(req.Timestamp)

metricKeys := make([]string, 0, len(req.Metrics))
for k := range req.Metrics {
metricKeys = append(metricKeys, k)
}
sort.Strings(metricKeys)
metrics := make([]Metric, 0, len(metricKeys))
for _, k := range metricKeys {
metrics = append(metrics, Metric{Key: k, Value: req.Metrics[k], Timestamp: tsMs, Step: 0})
}

metaKeys := make([]string, 0, len(req.Metadata))
for k := range req.Metadata {
metaKeys = append(metaKeys, k)
}
sort.Strings(metaKeys)
tags := make([]Tag, 0, len(metaKeys))
for _, k := range metaKeys {
tags = append(tags, Tag{Key: k, Value: req.Metadata[k]})
}

params := make([]Param, 0)

payload := logBatchRequest{RunID: req.RunID, Metrics: metrics, Params: params, Tags: tags}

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
