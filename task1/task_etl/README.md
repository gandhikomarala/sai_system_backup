# Task Documentation: migrate-legacy-log-etl

This task requires replacing a legacy awk log parsing script (`/app/legacy/import_logs.awk`) with a Python ETL pipeline package (`atlas_etl.pipeline.process_cdn_logs`). The system processes access logs for AtlasCDN stored in gzipped JSONL files under `/app/data/logs/` and visitor mapping CSV files under `/app/data/mappings/visitor_map.csv`.

The Python function processes the gzipped log files, performs request deduplication based on `request_id` keeping the record with the earliest timestamp, joins `visitor_id` to `account_id` with an `"UNMAPPED"` fallback, and inserts records into a SQLite database located at `/app/output/cdn_analytics.db`.

The SQLite database contains two main tables. The `raw_requests` table stores deduplicated raw request fields with `request_id` as primary key. The `account_daily_summary` table calculates daily aggregated metrics grouped by `account_id` and `date` (`YYYY-MM-DD`), including total request count, total bytes, error count (status code >= 400), and average response time rounded to 2 decimal places.

Additionally, two summary reports are generated under `/app/output/reports/`. The `account_billing_summary.json` file contains a JSON array sorted by `account_id` ascending with total requests, total bytes, error rate rounded to 4 decimals, and top edge location. The `top_endpoints.csv` file contains endpoints sorted by request count descending, then url path ascending.

Verification is executed via pytest in an isolated verifier container, testing database table schemas, primary key deduplication, visitor mapping joins, daily aggregation math, and JSON and CSV report contents.
