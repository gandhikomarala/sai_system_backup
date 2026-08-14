package harness

import (
	"fmt"
)

// EvalRequest represents the legacy submission format
type EvalRequest struct {
	RunID     string             `json:"run_id"`
	Timestamp interface{}        `json:"timestamp"`
	Metrics   map[string]float64 `json:"metrics"`
	Metadata  map[string]string  `json:"metadata"`
}

// Logger defines the interface for experiment tracking
type Logger interface {
	LogRun(req EvalRequest) error
}

type Harness struct {
	logger Logger
}

func New(logger Logger) *Harness {
	return &Harness{
		logger: logger,
	}
}

func (h *Harness) Process(req EvalRequest) error {
	if req.RunID == "" {
		return fmt.Errorf("missing run_id")
	}
	
	// Delegate to the tracking logger
	return h.logger.LogRun(req)
}
