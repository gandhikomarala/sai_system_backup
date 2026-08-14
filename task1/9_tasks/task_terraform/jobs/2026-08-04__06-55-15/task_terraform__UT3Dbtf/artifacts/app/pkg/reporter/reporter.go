// Package reporter renders a sorted, deterministic audit report from findings.
package reporter

import (
	"fmt"
	"sort"
	"strings"

	"paletteops-worker/pkg/classifier"
)

var severityRank = map[string]int{
	"CRITICAL": 4,
	"HIGH":     3,
	"MEDIUM":   2,
	"LOW":      1,
}

// Render sorts findings and produces the canonical audit report string.
func Render(findings []classifier.Finding) string {
	sort.SliceStable(findings, func(i, j int) bool {
		wi, wj := severityRank[findings[i].Severity], severityRank[findings[j].Severity]
		if wi != wj {
			return wi > wj
		}
		return findings[i].ResourceID < findings[j].ResourceID
	})

	var sb strings.Builder
	sb.WriteString("=== PALETTEOPS TERRAFORM AUDIT REPORT ===\n")
	sb.WriteString(fmt.Sprintf("FINDINGS COUNT: %d\n", len(findings)))
	for _, f := range findings {
		sb.WriteString(fmt.Sprintf("[%s] %s | Resource: %s.%s | Reason: %s\n",
			f.Severity, f.PolicyID, f.ResourceType, f.ResourceID, f.Reason))
	}
	sb.WriteString("=== END REPORT ===\n")
	return sb.String()
}
