package harness

import "fmt"

// EvalRequest represents the legacy submission format.
type EvalRequest struct {
	RunID string `json:"run_id"`

	// Timestamp is intentionally flexible because legacy producers emitted both
	// Unix seconds (including fractional seconds) and Unix milliseconds.
	Timestamp interface{}        `json:"timestamp"`
	Metrics   map[string]float64 `json:"metrics"`

	// Parameters is the legacy long-form name. Params is also accepted for
	// producers which used the MLflow-style short name.
	Parameters map[string]interface{} `json:"parameters"`
	Params     map[string]interface{} `json:"params"`
	Metadata   map[string]string      `json:"metadata"`
}

// Logger defines the interface for experiment tracking.
type Logger interface {
	LogRun(req EvalRequest) error
}

type Harness struct {
	logger Logger
}

func New(logger Logger) *Harness {
	return &Harness{logger: logger}
}

func (h *Harness) Process(req EvalRequest) error {
	if req.RunID == "" {
		return fmt.Errorf("missing run_id")
	}
	return h.logger.LogRun(req)
}
