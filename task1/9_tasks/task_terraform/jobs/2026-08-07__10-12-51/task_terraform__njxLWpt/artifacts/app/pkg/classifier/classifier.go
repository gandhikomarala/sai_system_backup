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
	findings := make([]Finding, 0)
	for _, e := range entries {
		cfg := e.Config
		switch e.ResourceType {
		case "aws_s3_bucket_acl":
			acl, _ := cfg["acl"].(string)
			if acl == "public-read" || acl == "public-read-write" {
				findings = append(findings, Finding{
					Severity: "CRITICAL", PolicyID: "PUBLIC_GALLERY_EXPOSURE",
					ResourceType: e.ResourceType, ResourceID: e.ResourceID,
					Reason: fmt.Sprintf("Bucket ACL '%s' exposes proof gallery to the public", acl),
				})
			}

		case "aws_s3_bucket_public_access_block":
			blockACLs, _ := cfg["block_public_acls"].(bool)
			blockPolicy, _ := cfg["block_public_policy"].(bool)
			ignoreACLs, _ := cfg["ignore_public_acls"].(bool)
			restrictBuckets, _ := cfg["restrict_public_buckets"].(bool)
			// Every control is required; one disabled control is enough to permit
			// an unintended public exposure path.
			if !blockACLs || !blockPolicy || !ignoreACLs || !restrictBuckets {
				findings = append(findings, Finding{
					Severity: "CRITICAL", PolicyID: "PUBLIC_GALLERY_EXPOSURE",
					ResourceType: e.ResourceType, ResourceID: e.ResourceID,
					Reason: "Public access block settings are not fully enabled",
				})
			}

		case "aws_s3_object":
			// Only export metadata objects are governed by this policy. Ordinary
			// S3 objects do not necessarily carry PaletteOps watermark fields.
			_, hasEnabled := cfg["watermark_enabled"]
			_, hasOpacity := cfg["watermark_opacity"]
			_, hasWatermark := cfg["export_watermark"]
			_, hasFormat := cfg["export_format"]
			if !hasEnabled && !hasOpacity && !hasWatermark && !hasFormat {
				continue
			}
			wmEnabled, _ := cfg["watermark_enabled"].(bool)
			wmOpacity, _ := cfg["watermark_opacity"].(float64)
			exportWM, _ := cfg["export_watermark"].(string)
			exportFmt, _ := cfg["export_format"].(string)
			if !wmEnabled || wmOpacity < 0.5 || strings.EqualFold(exportWM, "none") || strings.HasPrefix(strings.ToLower(exportFmt), "raw") {
				findings = append(findings, Finding{
					Severity: "HIGH", PolicyID: "UNWATERMARKED_EXPORT",
					ResourceType: e.ResourceType, ResourceID: e.ResourceID,
					Reason: "Export object is missing watermark or has insecure format",
				})
			}

		case "aws_cloudfront_distribution":
			dcb, ok := cfg["default_cache_behavior"].(map[string]interface{})
			if !ok {
				continue
			}
			pathPattern, _ := dcb["path_pattern"].(string)
			path := strings.ToLower(pathPattern)
			isDynamicRoute := strings.HasPrefix(path, "/preview") || strings.HasPrefix(path, "/proof")
			if !isDynamicRoute {
				continue
			}
			defaultTTL, _ := dcb["default_ttl"].(float64)
			fwdValues, _ := dcb["forwarded_values"].(map[string]interface{})
			queryString, _ := fwdValues["query_string"].(bool)
			// Either a day-or-long TTL or failure to vary on query parameters is
			// unsafe for user-specific preview and proof responses.
			if defaultTTL >= 86400 || !queryString {
				findings = append(findings, Finding{
					Severity: "HIGH", PolicyID: "BROAD_CDN_CACHE",
					ResourceType: e.ResourceType, ResourceID: e.ResourceID,
					Reason: fmt.Sprintf("Dynamic route %s has unsafe caching (default_ttl=%.0f, query_string=%t)", pathPattern, defaultTTL, queryString),
				})
			}

		case "aws_s3_bucket_lifecycle_configuration":
			rules, _ := cfg["rules"].([]interface{})
			if len(rules) == 0 {
				findings = append(findings, Finding{
					Severity: "MEDIUM", PolicyID: "MISSING_RETENTION_LIMIT",
					ResourceType: e.ResourceType, ResourceID: e.ResourceID,
					Reason: "Lifecycle configuration has no retention rules",
				})
				continue
			}
			for _, raw := range rules {
				rule, _ := raw.(map[string]interface{})
				status, _ := rule["status"].(string)
				expMap, _ := rule["expiration"].(map[string]interface{})
				expDays, _ := expMap["days"].(float64)
				nonCurMap, _ := rule["noncurrent_version_expiration"].(map[string]interface{})
				nonCurDays, _ := nonCurMap["noncurrent_days"].(float64)
				if status != "Enabled" || expDays <= 0 || expDays > 90 || nonCurDays <= 0 || nonCurDays > 90 {
					findings = append(findings, Finding{
						Severity: "MEDIUM", PolicyID: "MISSING_RETENTION_LIMIT",
						ResourceType: e.ResourceType, ResourceID: e.ResourceID,
						Reason: fmt.Sprintf("Lifecycle rule '%v' has missing or excessive retention (status=%s, expiration_days=%.0f, noncurrent_days=%.0f)", rule["id"], status, expDays, nonCurDays),
					})
					break
				}
			}
		}
	}
	return findings
}
