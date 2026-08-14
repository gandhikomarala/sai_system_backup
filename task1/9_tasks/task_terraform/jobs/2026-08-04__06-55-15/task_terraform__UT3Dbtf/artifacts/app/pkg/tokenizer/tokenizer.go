// Package tokenizer parses Terraform plan and apply log files into a
// canonical []LogEntry slice. Plan logs are a JSON array; apply logs are
// newline-delimited JSON (NDJSON).
package tokenizer

import (
	"bufio"
	"encoding/json"
	"os"
)

// LogEntry is the canonical representation of a single Terraform log event.
type LogEntry struct {
	Timestamp    string                 `json:"timestamp"`
	ResourceType string                 `json:"resource_type"`
	ResourceID   string                 `json:"resource_id"`
	ChangeType   string                 `json:"change_type"`
	Module       string                 `json:"module"`
	Config       map[string]interface{} `json:"config"`
}

// ParsePlanLogs reads a JSON-array plan corpus file and returns []LogEntry.
func ParsePlanLogs(path string) ([]LogEntry, error) {
	data, err := os.ReadFile(path)
	if err != nil {
		return nil, err
	}
	var entries []LogEntry
	if err := json.Unmarshal(data, &entries); err != nil {
		return nil, err
	}
	return entries, nil
}

// ParseApplyLogs reads a newline-delimited JSON apply corpus file and returns []LogEntry.
func ParseApplyLogs(path string) ([]LogEntry, error) {
	f, err := os.Open(path)
	if err != nil {
		return nil, err
	}
	defer f.Close()

	var entries []LogEntry
	scanner := bufio.NewScanner(f)
	for scanner.Scan() {
		line := scanner.Text()
		if line == "" {
			continue
		}
		var e LogEntry
		if err := json.Unmarshal([]byte(line), &e); err != nil {
			continue
		}
		entries = append(entries, e)
	}
	return entries, scanner.Err()
}
