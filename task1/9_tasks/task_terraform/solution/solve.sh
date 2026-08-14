#!/bin/bash
set -e

APP_DIR="${APP_DIR:-/app}"
if [ ! -d "$APP_DIR" ]; then
    APP_DIR="$(cd "$(dirname "$0")/../environment/app" 2>/dev/null || cd "$(dirname "$0")/../environment" && pwd)"
fi

mkdir -p "$APP_DIR/pkg/tokenizer" "$APP_DIR/pkg/classifier" "$APP_DIR/pkg/reporter"

# ---------------------------------------------------------------
# Fix 1: tokenizer.go — wrong JSON tag "type" → "resource_type"
#         + ParseApplyLogs opens os.Stdin instead of the given path
# ---------------------------------------------------------------
cat << 'EOF' > "$APP_DIR/pkg/tokenizer/tokenizer.go"
package tokenizer

import (
	"bufio"
	"encoding/json"
	"os"
)

type LogEntry struct {
	Timestamp    string                 `json:"timestamp"`
	ResourceType string                 `json:"resource_type"`
	ResourceID   string                 `json:"resource_id"`
	ChangeType   string                 `json:"change_type"`
	Module       string                 `json:"module"`
	Config       map[string]interface{} `json:"config"`
}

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
EOF

# ---------------------------------------------------------------
# Fix 2: classifier.go — three policy bugs:
#   a) PUBLIC_GALLERY_EXPOSURE: OR → AND (all four must be false)
#   b) BROAD_CDN_CACHE: > 86400 → >= 86400
#   c) MISSING_RETENTION_LIMIT: < 90 → > 90
# ---------------------------------------------------------------
cat << 'EOF' > "$APP_DIR/pkg/classifier/classifier.go"
package classifier

import (
	"fmt"
	"strings"

	"paletteops-worker/pkg/tokenizer"
)

type Finding struct {
	Severity     string
	PolicyID     string
	ResourceType string
	ResourceID   string
	Reason       string
}

func Classify(entries []tokenizer.LogEntry) []Finding {
	var findings []Finding

	for _, e := range entries {
		cfg := e.Config

		switch e.ResourceType {

		case "aws_s3_bucket_acl":
			if acl, _ := cfg["acl"].(string); acl == "public-read" || acl == "public-read-write" {
				findings = append(findings, Finding{
					Severity:     "CRITICAL",
					PolicyID:     "PUBLIC_GALLERY_EXPOSURE",
					ResourceType: e.ResourceType,
					ResourceID:   e.ResourceID,
					Reason:       fmt.Sprintf("Bucket ACL '%s' exposes proof gallery to the public", acl),
				})
			}

		case "aws_s3_bucket_public_access_block":
			blockACLs, _ := cfg["block_public_acls"].(bool)
			blockPolicy, _ := cfg["block_public_policy"].(bool)
			ignoreACLs, _ := cfg["ignore_public_acls"].(bool)
			restrictBuckets, _ := cfg["restrict_public_buckets"].(bool)
			// FIX: ALL four must be false to be fully unprotected
			if !blockACLs && !blockPolicy && !ignoreACLs && !restrictBuckets {
				findings = append(findings, Finding{
					Severity:     "CRITICAL",
					PolicyID:     "PUBLIC_GALLERY_EXPOSURE",
					ResourceType: e.ResourceType,
					ResourceID:   e.ResourceID,
					Reason:       "Public access block settings are not fully enabled",
				})
			}

		case "aws_s3_object":
			wmEnabled, _ := cfg["watermark_enabled"].(bool)
			wmOpacity, _ := cfg["watermark_opacity"].(float64)
			exportWM, _ := cfg["export_watermark"].(string)
			exportFmt, _ := cfg["export_format"].(string)
			if !wmEnabled || wmOpacity < 0.5 || exportWM == "none" || strings.HasPrefix(exportFmt, "raw") {
				findings = append(findings, Finding{
					Severity:     "HIGH",
					PolicyID:     "UNWATERMARKED_EXPORT",
					ResourceType: e.ResourceType,
					ResourceID:   e.ResourceID,
					Reason:       "Export object is missing watermark or has insecure format",
				})
			}

		case "aws_cloudfront_distribution":
			if dcb, ok := cfg["default_cache_behavior"].(map[string]interface{}); ok {
				pathPattern, _ := dcb["path_pattern"].(string)
				defaultTTL, _ := dcb["default_ttl"].(float64)
				fwdValues, _ := dcb["forwarded_values"].(map[string]interface{})
				queryString, _ := fwdValues["query_string"].(bool)
				isPreviewRoute := strings.HasPrefix(pathPattern, "/preview") || strings.HasPrefix(pathPattern, "/proof")
				// FIX: >= 86400 (not strictly greater)
				if isPreviewRoute && defaultTTL >= 86400 && !queryString {
					findings = append(findings, Finding{
						Severity:     "HIGH",
						PolicyID:     "BROAD_CDN_CACHE",
						ResourceType: e.ResourceType,
						ResourceID:   e.ResourceID,
						Reason:       fmt.Sprintf("Dynamic route %s has excessive default_ttl=%.0f with query_string forwarding disabled", pathPattern, defaultTTL),
					})
				}
			}

		case "aws_s3_bucket_lifecycle_configuration":
			rules, _ := cfg["rules"].([]interface{})
			for _, r := range rules {
				rule, _ := r.(map[string]interface{})
				status, _ := rule["status"].(string)
				expMap, _ := rule["expiration"].(map[string]interface{})
				expDays, _ := expMap["days"].(float64)
				nonCurMap, _ := rule["noncurrent_version_expiration"].(map[string]interface{})
				nonCurDays, _ := nonCurMap["noncurrent_days"].(float64)
				// FIX: > 90 (too long retention), not < 90
				if status == "Disabled" || expDays == 0 || nonCurDays > 90 {
					findings = append(findings, Finding{
						Severity:     "MEDIUM",
						PolicyID:     "MISSING_RETENTION_LIMIT",
						ResourceType: e.ResourceType,
						ResourceID:   e.ResourceID,
						Reason: fmt.Sprintf(
							"Lifecycle rule '%s' has missing or excessive retention (status=%s, expiration_days=%.0f, noncurrent_days=%.0f)",
							rule["id"], status, expDays, nonCurDays,
						),
					})
					break
				}
			}
		}
	}

	return findings
}
EOF

# ---------------------------------------------------------------
# Fix 3: reporter.go — incomplete sort keys
#         Add PolicyID and ResourceType between Severity and ResourceID
# ---------------------------------------------------------------
cat << 'EOF' > "$APP_DIR/pkg/reporter/reporter.go"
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

func Render(findings []classifier.Finding) string {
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
EOF

# Build
cd "$APP_DIR"
go build -o paletteops-worker .
chmod +x paletteops-worker

echo "Oracle solution: all bugs fixed and paletteops-worker built successfully."
