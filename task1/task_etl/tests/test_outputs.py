import os
import csv
import json
import sqlite3
from pathlib import Path

def resolve_artifact_path(relative_path: str) -> Path:
    """
    Resolves artifact path across standard locations in Terminus 3 verifier:
    1. /app/output/ (direct container target)
    2. /logs/artifacts/ (shared host-bind mount target)
    3. /logs/artifacts/output/ (nested artifact mount target)
    """
    candidates = [
        Path(f"/app/output/{relative_path}"),
        Path(f"/logs/artifacts/{relative_path}"),
        Path(f"/logs/artifacts/output/{relative_path}")
    ]
    for p in candidates:
        if p.exists():
            return p
    return candidates[0]

def test_sqlite_db_exists_and_valid():
    """Verify that cdn_analytics.db exists and is a valid SQLite file."""
    db_path = resolve_artifact_path("cdn_analytics.db")
    assert db_path.exists(), f"Database file cdn_analytics.db does not exist at checked paths"
    assert db_path.stat().st_size > 0, f"Database file {db_path} is empty"

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
    tables = [r[0] for r in cursor.fetchall()]
    conn.close()

    assert "raw_requests" in tables, "Table 'raw_requests' missing in SQLite DB"
    assert "account_daily_summary" in tables, "Table 'account_daily_summary' missing in SQLite DB"

def test_sqlite_tables_and_deduplication():
    """Verify raw_requests table contents and deduplication (7 deduped records out of 8 inputs)."""
    db_path = resolve_artifact_path("cdn_analytics.db")
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    cursor.execute("SELECT COUNT(*) FROM raw_requests;")
    count = cursor.fetchone()[0]
    assert count == 7, f"Expected 7 deduplicated records in raw_requests, got {count}"

    # Verify req_dup_001 timestamp (earliest timestamp wins)
    cursor.execute("SELECT timestamp FROM raw_requests WHERE request_id = 'req_dup_001';")
    row = cursor.fetchone()
    assert row is not None, "Deduplicated record req_dup_001 not found"
    assert row[0] == "2026-04-01T10:00:00.000Z", f"Expected earliest timestamp 10:00:00, got {row[0]}"

    conn.close()

def test_visitor_account_mapping_joins():
    """Verify visitor_id to account_id mapping join results."""
    db_path = resolve_artifact_path("cdn_analytics.db")
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    cursor.execute("SELECT account_id FROM raw_requests WHERE visitor_id = 'v_1001' LIMIT 1;")
    acc_id = cursor.fetchone()[0]
    assert acc_id == "acc_enterprise_01", f"Expected acc_enterprise_01, got {acc_id}"

    cursor.execute("SELECT account_id FROM raw_requests WHERE visitor_id = 'v_unknown_999' LIMIT 1;")
    unmapped_acc = cursor.fetchone()[0]
    assert unmapped_acc == "UNMAPPED", f"Expected UNMAPPED for unknown visitor, got {unmapped_acc}"

    conn.close()

def test_account_daily_summary_aggregates():
    """Verify account_daily_summary table calculations."""
    db_path = resolve_artifact_path("cdn_analytics.db")
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    cursor.execute("SELECT account_id, date, total_requests, total_bytes_sent, error_count, avg_response_time_ms FROM account_daily_summary ORDER BY account_id, date;")
    rows = cursor.fetchall()
    conn.close()

    assert len(rows) > 0, "No rows found in account_daily_summary"

    summary_map = {(r[0], r[1]): r for r in rows}

    assert ("acc_pro_02", "2026-04-01") in summary_map, "Missing summary for acc_pro_02 on 2026-04-01"
    row_pro = summary_map[("acc_pro_02", "2026-04-01")]
    assert row_pro[4] == 1, f"Expected error_count 1 for acc_pro_02, got {row_pro[4]}"

def test_billing_summary_json_report():
    """Verify account_billing_summary.json formatting, sorting, and values."""
    json_path = resolve_artifact_path("reports/account_billing_summary.json")
    if not json_path.exists():
        json_path = resolve_artifact_path("account_billing_summary.json")

    assert json_path.exists(), f"Report account_billing_summary.json does not exist"
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    assert isinstance(data, list), "Billing summary report must be a JSON array"
    assert len(data) > 0

    account_ids = [item["account_id"] for item in data]
    assert account_ids == sorted(account_ids), "Billing summary array must be sorted by account_id ascending"

    for item in data:
        for key in ["account_id", "total_requests", "total_bytes_sent", "error_rate", "top_edge_location"]:
            assert key in item, f"Billing summary item missing key '{key}'"
        assert isinstance(item["error_rate"], (int, float))

def test_top_endpoints_csv_report():
    """Verify top_endpoints.csv formatting and sorting."""
    csv_path = resolve_artifact_path("reports/top_endpoints.csv")
    if not csv_path.exists():
        csv_path = resolve_artifact_path("top_endpoints.csv")

    assert csv_path.exists(), f"Report top_endpoints.csv does not exist"

    rows = []
    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.reader(f)
        header = next(reader)
        assert header == ["url_path", "request_count", "total_bytes"], f"Invalid CSV header: {header}"
        for row in reader:
            rows.append((row[0], int(row[1]), int(row[2])))

    assert len(rows) > 0

    sorted_rows = sorted(rows, key=lambda x: (-x[1], x[0]))
    assert rows == sorted_rows, f"CSV rows not properly sorted by request_count desc, url_path asc"
