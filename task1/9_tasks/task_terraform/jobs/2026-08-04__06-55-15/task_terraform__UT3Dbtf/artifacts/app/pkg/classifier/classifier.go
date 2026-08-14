// Package classifier applies Terraform resource configurations against
// PaletteOps security policy rules and returns policy violations.
package classifier

import (
	"fmt"
	"strings"

	"paletteops-worker/pkg/tokenizer"
)

// Finding represents a single policy violation detected in the audit.
type Finding struct {
	Severity     string
	PolicyID     string
	ResourceType string
	ResourceID   string
	Reason       string
}

// Classify evaluates each log entry against all registered policies
// and returns the full list of violations found.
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
				}
			}
		}
	}

	return findings
}
