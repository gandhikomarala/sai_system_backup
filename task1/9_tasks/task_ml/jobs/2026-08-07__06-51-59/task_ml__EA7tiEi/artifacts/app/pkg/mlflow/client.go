package mlflow

import (
	"bytes"
	"encoding/json"
	"fmt"
	"net/http"
	"sort"
	"strconv"
	"time"

	"eval-harness/pkg/harness"
)

type Client struct {
	baseURL    string
	httpClient *http.Client
}

func NewClient(url string) *Client {
	return &Client{
		baseURL:    url,
		httpClient: &http.Client{Timeout: 30 * time.Second},
	}
}

// Metric matches the MLflow 2.0 REST schema for a metric entry.
type Metric struct {
	Key       string  `json:"key"`
	Value     float64 `json:"value"`
	Timestamp int64   `json:"timestamp"`
	Step      int64   `json:"step"`
}

// Param matches the MLflow 2.0 REST schema for a param entry.
type Param struct {
	Key   string `json:"key"`
	Value string `json:"value"`
}

// Tag matches the MLflow 2.0 REST schema for a tag entry.
type Tag struct {
	Key   string `json:"key"`
	Value string `json:"value"`
}

// logBatchRequest is the payload for POST /api/2.0/mlflow/runs/log-batch
type logBatchRequest struct {
	RunID   string   `json:"run_id"`
	Metrics []Metric `json:"metrics"`
	Params  []Param  `json:"params"`
	Tags    []Tag    `json:"tags"`
}

func (c *Client) LogRun(req harness.EvalRequest) error {
	ts := normalizeTimestamp(req.Timestamp)

	metricKeys := make([]string, 0, len(req.Metrics))
	for k := range req.Metrics {
		metricKeys = append(metricKeys, k)
	}
	sort.Strings(metricKeys)

	metrics := make([]Metric, 0, len(metricKeys))
	for _, k := range metricKeys {
		metrics = append(metrics, Metric{Key: k, Value: req.Metrics[k], Timestamp: ts, Step: 0})
	}

	tagKeys := make([]string, 0, len(req.Metadata))
	for k := range req.Metadata {
		tagKeys = append(tagKeys, k)
	}
	sort.Strings(tagKeys)

	// Every metadata field becomes its own tag, including internal keys that
	// are prefixed with an underscore. Nothing is dropped or overwritten.
	tags := make([]Tag, 0, len(tagKeys))
	for _, k := range tagKeys {
		tags = append(tags, Tag{Key: k, Value: req.Metadata[k]})
	}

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

	if resp.StatusCode >= 400 {
		return fmt.Errorf("mlflow api rejected request with status: %d", resp.StatusCode)
	}

	return nil
}

// normalizeTimestamp converts legacy timestamp values into Unix epoch
// milliseconds, which is what the MLflow tracking API requires.
func normalizeTimestamp(v interface{}) int64 {
	var f float64
	switch t := v.(type) {
	case nil:
		return time.Now().UnixMilli()
	case float64:
		f = t
	case float32:
		f = float64(t)
	case int:
		f = float64(t)
	case int64:
		f = float64(t)
	case json.Number:
		parsed, err := t.Float64()
		if err != nil {
			return time.Now().UnixMilli()
		}
		f = parsed
	case string:
		parsed, err := strconv.ParseFloat(t, 64)
		if err != nil {
			if tm, terr := time.Parse(time.RFC3339, t); terr == nil {
				return tm.UnixMilli()
			}
			return time.Now().UnixMilli()
		}
		f = parsed
	default:
		return time.Now().UnixMilli()
	}

	if f <= 0 {
		return time.Now().UnixMilli()
	}

	// Values smaller than 1e12 are (possibly fractional) seconds; scale to ms.
	if f < 1e12 {
		f = f * 1000.0
	}

	return int64(f)
}
