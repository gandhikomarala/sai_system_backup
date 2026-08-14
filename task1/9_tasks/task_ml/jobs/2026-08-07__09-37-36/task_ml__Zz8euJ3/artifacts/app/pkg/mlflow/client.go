package mlflow

import (
	"bytes"
	"encoding/json"
	"fmt"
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

// Metric follows the MLflow 2.0 Metric schema. Timestamp and step are
// required by the batch logging API.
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

type logRequest struct {
	RunID   string   `json:"run_id"`
	Metrics []Metric `json:"metrics"`
	Params  []Param  `json:"params"`
	Tags    []Tag    `json:"tags"`
}

func timestampMillis(raw interface{}) (int64, error) {
	var value float64
	var err error

	switch v := raw.(type) {
	case float64:
		value = v
	case float32:
		value = float64(v)
	case int:
		value = float64(v)
	case int64:
		value = float64(v)
	case json.Number:
		value, err = strconv.ParseFloat(string(v), 64)
	case string:
		value, err = strconv.ParseFloat(v, 64)
	case nil:
		return 0, fmt.Errorf("missing timestamp")
	default:
		return 0, fmt.Errorf("unsupported timestamp type %T", raw)
	}
	if err != nil || math.IsNaN(value) || math.IsInf(value, 0) {
		return 0, fmt.Errorf("invalid timestamp %v", raw)
	}
	// Values before 10^12 are legacy Unix seconds. This also handles
	// fractional seconds while leaving Unix millisecond values unchanged.
	if math.Abs(value) < 1e12 {
		value *= 1000
	}
	return int64(math.Round(value)), nil
}

func parameterString(value interface{}) string {
	switch v := value.(type) {
	case string:
		return v
	case nil:
		return ""
	case json.Number:
		return string(v)
	case bool:
		return strconv.FormatBool(v)
	case float64:
		return strconv.FormatFloat(v, 'g', -1, 64)
	case float32:
		return strconv.FormatFloat(float64(v), 'g', -1, 32)
	case int:
		return strconv.Itoa(v)
	case int64:
		return strconv.FormatInt(v, 10)
	default:
		encoded, err := json.Marshal(v)
		if err == nil {
			return string(encoded)
		}
		return fmt.Sprint(v)
	}
}

func sortedKeys[V any](values map[string]V) []string {
	keys := make([]string, 0, len(values))
	for key := range values {
		keys = append(keys, key)
	}
	sort.Strings(keys)
	return keys
}

func (c *Client) LogRun(req harness.EvalRequest) error {
	tsMs, err := timestampMillis(req.Timestamp)
	if err != nil {
		return err
	}

	// Allocate all slices even when empty so the batch API always receives its
	// required array-based schema rather than null or omitted fields.
	metrics := make([]Metric, 0, len(req.Metrics))
	for _, key := range sortedKeys(req.Metrics) {
		metrics = append(metrics, Metric{
			Key: key, Value: req.Metrics[key], Timestamp: tsMs, Step: 0,
		})
	}

	params := make([]Param, 0, len(req.Parameters)+len(req.Params))
	for _, key := range sortedKeys(req.Parameters) {
		params = append(params, Param{Key: key, Value: parameterString(req.Parameters[key])})
	}
	for _, key := range sortedKeys(req.Params) {
		params = append(params, Param{Key: key, Value: parameterString(req.Params[key])})
	}

	// Metadata is translated verbatim into tags. In particular, underscore-
	// prefixed/internal fields are legacy trace data and must not be filtered.
	tags := make([]Tag, 0, len(req.Metadata))
	for _, key := range sortedKeys(req.Metadata) {
		tags = append(tags, Tag{Key: key, Value: req.Metadata[key]})
	}

	data, err := json.Marshal(logRequest{
		RunID: req.RunID, Metrics: metrics, Params: params, Tags: tags,
	})
	if err != nil {
		return fmt.Errorf("failed to marshal payload: %w", err)
	}

	httpReq, err := http.NewRequest(http.MethodPost,
		c.baseURL+"/api/2.0/mlflow/runs/log-batch", bytes.NewReader(data))
	if err != nil {
		return fmt.Errorf("failed to create request: %w", err)
	}
	httpReq.Header.Set("Content-Type", "application/json")

	resp, err := c.httpClient.Do(httpReq)
	if err != nil {
		return fmt.Errorf("http error: %w", err)
	}
	defer resp.Body.Close()
	if resp.StatusCode < 200 || resp.StatusCode >= 300 {
		return fmt.Errorf("mlflow api rejected request with status: %d", resp.StatusCode)
	}
	return nil
}
