package main

import (
	"flag"
	"fmt"
	"os"

	"paletteops-worker/pkg/classifier"
	"paletteops-worker/pkg/reporter"
	"paletteops-worker/pkg/tokenizer"
)

func main() {
	corpusPath := flag.String("corpus", "/app/corpus/terraform_plan_logs.json", "Path to Terraform log corpus")
	applyPath := flag.String("apply", "/app/corpus/terraform_apply_logs.ndjson", "Path to Terraform apply log corpus (NDJSON)")
	outputPath := flag.String("output", "/tmp/remediation_snapshot.txt", "Path to write remediation snapshot")
	flag.Parse()

	planEntries, err := tokenizer.ParsePlanLogs(*corpusPath)
	if err != nil {
		fmt.Fprintf(os.Stderr, "ERROR parsing plan logs: %v\n", err)
		os.Exit(1)
	}

	applyEntries, err := tokenizer.ParseApplyLogs(*applyPath)
	if err != nil {
		fmt.Fprintf(os.Stderr, "ERROR parsing apply logs: %v\n", err)
		os.Exit(1)
	}

	allEntries := append(planEntries, applyEntries...)

	findings := classifier.Classify(allEntries)

	report := reporter.Render(findings)
	fmt.Print(report)

	if err := os.WriteFile(*outputPath, []byte(report), 0644); err != nil {
		fmt.Fprintf(os.Stderr, "ERROR writing output: %v\n", err)
		os.Exit(1)
	}
}
