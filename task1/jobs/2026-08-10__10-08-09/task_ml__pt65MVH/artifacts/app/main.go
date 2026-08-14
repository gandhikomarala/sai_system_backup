package main

import (
	"bufio"
	"encoding/json"
	"fmt"
	"log"
	"os"

	"eval-harness/pkg/harness"
	"eval-harness/pkg/mlflow"
)

func main() {
	mlflowURL := os.Getenv("MLFLOW_TRACKING_URI")
	if mlflowURL == "" {
		mlflowURL = "http://localhost:5000"
	}

	client := mlflow.NewClient(mlflowURL)
	evalHarness := harness.New(client)

	f, err := os.Open("api_fixtures/eval_requests.ndjson")
	if err != nil {
		log.Fatalf("Failed to open fixtures: %v", err)
	}
	defer f.Close()

	scanner := bufio.NewScanner(f)
	count := 0
	for scanner.Scan() {
		line := scanner.Text()
		if line == "" {
			continue
		}

		var req harness.EvalRequest
		if err := json.Unmarshal([]byte(line), &req); err != nil {
			log.Printf("Failed to parse line: %v", err)
			continue
		}

		if err := evalHarness.Process(req); err != nil {
			log.Printf("Failed to process request %s: %v", req.RunID, err)
		} else {
			count++
		}
	}

	if err := scanner.Err(); err != nil {
		log.Fatalf("Error reading fixtures: %v", err)
	}

	fmt.Printf("Successfully processed %d evaluation requests\n", count)
}
