package mlflow

import (
	"bytes"
	"encoding/json"
	"fmt"
	"net/http"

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
}

func (c *Client) LogRun(req harness.EvalRequest) error {
	var metrics []Metric
	for k, v := range req.Metrics {
		metrics = append(metrics, Metric{
			Key:       k,
			Value:     v,
			Timestamp: 0,
		})
	}

	payload := logRequest{
		RunID:   req.RunID,
		Metrics: metrics,
	}

	data, err := json.Marshal(payload)
	if err != nil {
		return fmt.Errorf("failed to marshal payload: %w", err)
	}

	url := fmt.Sprintf("%s/api/1.0/mlflow/runs/log", c.baseURL)
	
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

	return nil
}
