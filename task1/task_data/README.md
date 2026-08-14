# Recover pnpm NDJSON Telemetry with Python Record Linkage

This task recovers pnpm install telemetry events from corrupted gzip-compressed NDJSON log shards in `/app/fixtures/log_shards/*.ndjson.gz`.

## Core Features
1. **Streaming & Fault-Tolerant Parsing**:
   - Safely reads `.ndjson.gz` shards without loading entire files into memory.
   - Ignores truncated trailing lines and records malformed entries in an anomaly report.

2. **Session Reconstruction & Linkage**:
   - Groups events by `session_id`.
   - Computes `package_count`, `cache_hit_rate`, `total_duration_ms`, `has_failed_lifecycle`, and `status`.

3. **Verification**:
   - Validated against `/app/fixtures/golden_summary.json` via Pytest.

```bash
python3 -m pytest tests/test_outputs.py -v
```
