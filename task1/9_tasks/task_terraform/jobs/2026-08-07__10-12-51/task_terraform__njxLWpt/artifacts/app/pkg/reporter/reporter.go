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

func Render(input []classifier.Finding) string {
	// Do not reorder classifier output owned by the caller.
	findings := append([]classifier.Finding(nil), input...)
	sort.SliceStable(findings, func(i, j int) bool {
		wi, wj := severityRank[findings[i].Severity], severityRank[findings[j].Severity]
		if wi != wj {
			return wi > wj
		}
		if findings[i].PolicyID != findings[j].PolicyID {
			return findings[i].PolicyID < findings[j].PolicyID
		}
		if findings[i].ResourceType != findings[j].ResourceType {
			return findings[i].ResourceType < findings[j].ResourceType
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
