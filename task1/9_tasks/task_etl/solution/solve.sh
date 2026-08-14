#!/bin/bash
set -eo pipefail

cat << 'EOF' > /app/atlas_etl/pipeline.py
import os
import gzip
import json
import csv
import sqlite3
from pathlib import Path
from collections import defaultdict, Counter

def process_cdn_logs(log_dir: str, mapping_csv: str, db_path: str, output_dir: str) -> None:
    log_path = Path(log_dir)
    mapping_path = Path(mapping_csv)
    db_file = Path(db_path)
    reports_path = Path(output_dir)

    db_file.parent.mkdir(parents=True, exist_ok=True)
    reports_path.mkdir(parents=True, exist_ok=True)

    # 1. Load visitor mapping
    visitor_map = {}
    if mapping_path.exists():
        with open(mapping_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                visitor_map[row["visitor_id"]] = row["account_id"]

    # 2. Ingest and deduplicate log records (earliest timestamp wins)
    records_by_id = {}
    shards = sorted(list(log_path.glob("*.jsonl.gz")) + list(log_path.glob("*.jsonl")))

    for shard in shards:
        if shard.name.endswith(".gz"):
            f = gzip.open(shard, "rt", encoding="utf-8", errors="replace")
        else:
            f = open(shard, "r", encoding="utf-8", errors="replace")

        with f:
            for line in f:
                line_str = line.strip()
                if not line_str:
                    continue
                try:
                    data = json.loads(line_str)
                except Exception:
                    continue

                if not isinstance(data, dict):
                    continue

                req_id = data.get("request_id")
                ts = data.get("timestamp")
                visitor_id = data.get("visitor_id")

                if not req_id or not ts or not visitor_id:
                    continue

                # Deduplication logic
                if req_id not in records_by_id:
                    records_by_id[req_id] = data
                else:
                    if ts < records_by_id[req_id]["timestamp"]:
                        records_by_id[req_id] = data

    deduped_records = list(records_by_id.values())

    # Map account_id
    for rec in deduped_records:
        vid = rec["visitor_id"]
        rec["account_id"] = visitor_map.get(vid, "UNMAPPED")

    # 3. Populate SQLite Database
    conn = sqlite3.connect(db_file)
    with conn:
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS raw_requests (
                request_id TEXT PRIMARY KEY,
                timestamp TEXT NOT NULL,
                visitor_id TEXT NOT NULL,
                account_id TEXT NOT NULL,
                url_path TEXT NOT NULL,
                status_code INTEGER NOT NULL,
                bytes_sent INTEGER NOT NULL,
                response_time_ms REAL NOT NULL,
                edge_location TEXT NOT NULL
            );
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS account_daily_summary (
                account_id TEXT NOT NULL,
                date TEXT NOT NULL,
                total_requests INTEGER NOT NULL,
                total_bytes_sent INTEGER NOT NULL,
                error_count INTEGER NOT NULL,
                avg_response_time_ms REAL NOT NULL,
                PRIMARY KEY (account_id, date)
            );
        """)

        cursor.execute("DELETE FROM raw_requests;")
        cursor.execute("DELETE FROM account_daily_summary;")

        for rec in deduped_records:
            cursor.execute("""
                INSERT OR REPLACE INTO raw_requests
                (request_id, timestamp, visitor_id, account_id, url_path, status_code, bytes_sent, response_time_ms, edge_location)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                rec["request_id"],
                rec["timestamp"],
                rec["visitor_id"],
                rec["account_id"],
                rec.get("url_path", ""),
                int(rec.get("status_code", 200)),
                int(rec.get("bytes_sent", 0)),
                float(rec.get("response_time_ms", 0.0)),
                rec.get("edge_location", "UNKNOWN")
            ))

        cursor.execute("""
            INSERT INTO account_daily_summary (account_id, date, total_requests, total_bytes_sent, error_count, avg_response_time_ms)
            SELECT 
                account_id,
                substr(timestamp, 1, 10) as date,
                COUNT(*) as total_requests,
                SUM(bytes_sent) as total_bytes_sent,
                SUM(CASE WHEN status_code >= 400 THEN 1 ELSE 0 END) as error_count,
                ROUND(AVG(response_time_ms), 2) as avg_response_time_ms
            FROM raw_requests
            GROUP BY account_id, date;
        """)

    conn.close()

    # 4. Generate Reports
    account_groups = defaultdict(list)
    for rec in deduped_records:
        account_groups[rec["account_id"]].append(rec)

    billing_summary = []
    for acc_id in sorted(account_groups.keys()):
        recs = account_groups[acc_id]
        tot_req = len(recs)
        tot_bytes = sum(r.get("bytes_sent", 0) for r in recs)
        err_count = sum(1 for r in recs if r.get("status_code", 200) >= 400)
        err_rate = round(err_count / tot_req, 4) if tot_req > 0 else 0.0

        edge_counts = Counter(r.get("edge_location", "UNKNOWN") for r in recs)
        top_edge = sorted(edge_counts.items(), key=lambda x: (-x[1], x[0]))[0][0]

        billing_summary.append({
            "account_id": acc_id,
            "total_requests": tot_req,
            "total_bytes_sent": tot_bytes,
            "error_rate": err_rate,
            "top_edge_location": top_edge
        })

    with open(reports_path / "account_billing_summary.json", "w", encoding="utf-8") as f:
        json.dump(billing_summary, f, indent=2)

    endpoint_groups = defaultdict(lambda: {"count": 0, "bytes": 0})
    for rec in deduped_records:
        path = rec.get("url_path", "")
        endpoint_groups[path]["count"] += 1
        endpoint_groups[path]["bytes"] += rec.get("bytes_sent", 0)

    sorted_eps = sorted(
        endpoint_groups.items(),
        key=lambda x: (-x[1]["count"], x[0])
    )

    with open(reports_path / "top_endpoints.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["url_path", "request_count", "total_bytes"])
        for path, stats in sorted_eps:
            writer.writerow([path, stats["count"], stats["bytes"]])

EOF

python3 -m atlas_etl.cli --log-dir /app/data/logs --mapping-csv /app/data/mappings/visitor_map.csv --db-path /app/output/cdn_analytics.db --output-dir /app/output/reports

# Ensure outputs are also copied to /logs/artifacts for shared bind-mount verifier access
mkdir -p /logs/artifacts/reports /logs/artifacts/output/reports
cp /app/output/cdn_analytics.db /logs/artifacts/ 2>/dev/null || true
cp /app/output/cdn_analytics.db /logs/artifacts/output/ 2>/dev/null || true
cp -r /app/output/reports/* /logs/artifacts/reports/ 2>/dev/null || true
cp -r /app/output/reports/* /logs/artifacts/output/reports/ 2>/dev/null || true
