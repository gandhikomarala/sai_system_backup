#!/bin/bash
set -e

APP_DIR="${APP_DIR:-/app}"
if [ ! -d "$APP_DIR" ]; then
    APP_DIR="$(cd "$(dirname "$0")/../environment/app" 2>/dev/null || cd "$(dirname "$0")/../environment" && pwd)"
fi

mkdir -p "$APP_DIR/pkg/mlflow"

# Overwrite client.go with the correct schema, logic, and endpoint
cat << 'EOF' > "$APP_DIR/pkg/mlflow/client.go"
package mlflow

import (
	"bytes"
	"encoding/json"
	"fmt"
	"math"
	"net/http"
	"strings"

	"eval-harness/pkg/harness"
)

type Client struct {
	baseURL    string
	httpClient *http.Client
}

func NewClient(url string) *Client {
	return &Client{
		baseURL:    url,
		httpClient: &http.Client{},
	}
}

type Metric struct {
	Key       string  `json:"key"`
	Value     float64 `json:"value"`
	Timestamp int64   `json:"timestamp"`
}

type logRequest struct {
	RunID   string   `json:"run_id"`
	Metrics []Metric `json:"metrics,omitempty"`
	Tags    []Tag    `json:"tags,omitempty"`
}

type Tag struct {
	Key   string `json:"key"`
	Value string `json:"value"`
}

func (c *Client) LogRun(req harness.EvalRequest) error {
	var tags []Tag
	for k, v := range req.Metadata {
		// Filter out internal metadata
		if strings.HasPrefix(k, "_") {
			continue
		}
		tags = append(tags, Tag{
			Key:   k,
			Value: v,
		})
	}

	// Parse mixed radix timestamp safely
	var tsMs int64
	switch v := req.Timestamp.(type) {
	case float64:
		// json.Unmarshal parses all numbers to float64 for interface{}
		if v < 1000000000000 {
			tsMs = int64(math.Round(v * 1000))
		} else {
			tsMs = int64(v)
		}
	}

	var metrics []Metric
	for k, v := range req.Metrics {
		metrics = append(metrics, Metric{
			Key:       k,
			Value:     v,
			Timestamp: tsMs,
		})
	}

	payload := logRequest{
		RunID:   req.RunID,
		Metrics: metrics,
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
EOF
