import os
import gzip
import json
import csv
from pathlib import Path

def main():
    data_dir = Path("/app/data")
    logs_dir = data_dir / "logs"
    mappings_dir = data_dir / "mappings"

    logs_dir.mkdir(parents=True, exist_ok=True)
    mappings_dir.mkdir(parents=True, exist_ok=True)

    # 1. Generate visitor_map.csv
    visitor_mappings = [
        ("v_1001", "acc_enterprise_01", "enterprise"),
        ("v_1002", "acc_enterprise_01", "enterprise"),
        ("v_1003", "acc_pro_02", "pro"),
        ("v_1004", "acc_starter_03", "starter"),
        ("v_1005", "acc_pro_02", "pro"),
    ]

    with open(mappings_dir / "visitor_map.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["visitor_id", "account_id", "account_tier"])
        writer.writerows(visitor_mappings)

    # 2. Generate shard_001.jsonl.gz
    shard1 = [
        {"request_id": "req_001", "timestamp": "2026-04-01T10:00:00.000Z", "visitor_id": "v_1001", "url_path": "/api/v1/stream", "status_code": 200, "bytes_sent": 1048576, "response_time_ms": 45.2, "edge_location": "iad-01"},
        {"request_id": "req_002", "timestamp": "2026-04-01T10:01:15.000Z", "visitor_id": "v_1002", "url_path": "/index.html", "status_code": 200, "bytes_sent": 4096, "response_time_ms": 12.5, "edge_location": "iad-01"},
        {"request_id": "req_003", "timestamp": "2026-04-01T10:02:30.000Z", "visitor_id": "v_1003", "url_path": "/api/v1/stream", "status_code": 500, "bytes_sent": 512, "response_time_ms": 320.0, "edge_location": "fra-02"},
        {"request_id": "req_dup_001", "timestamp": "2026-04-01T10:00:00.000Z", "visitor_id": "v_1001", "url_path": "/assets/app.js", "status_code": 200, "bytes_sent": 32768, "response_time_ms": 15.0, "edge_location": "iad-01"}
    ]
    with gzip.open(logs_dir / "shard_001.jsonl.gz", "wt", encoding="utf-8") as f:
        for rec in shard1:
            f.write(json.dumps(rec) + "\n")

    # 3. Generate shard_002.jsonl.gz (Contains replayed req_dup_001 with later timestamp, and unmapped visitor v_unknown_999)
    shard2 = [
        {"request_id": "req_004", "timestamp": "2026-04-01T11:00:00.000Z", "visitor_id": "v_1004", "url_path": "/assets/app.js", "status_code": 200, "bytes_sent": 32768, "response_time_ms": 8.1, "edge_location": "nrt-01"},
        {"request_id": "req_dup_001", "timestamp": "2026-04-01T10:05:00.000Z", "visitor_id": "v_1001", "url_path": "/assets/app.js", "status_code": 200, "bytes_sent": 32768, "response_time_ms": 18.0, "edge_location": "iad-01"}, # REPLAYED - duplicate request_id
        {"request_id": "req_005", "timestamp": "2026-04-01T11:30:00.000Z", "visitor_id": "v_unknown_999", "url_path": "/api/v1/stream", "status_code": 404, "bytes_sent": 256, "response_time_ms": 50.0, "edge_location": "fra-02"}, # UNMAPPED visitor
        {"request_id": "req_006", "timestamp": "2026-04-02T08:15:00.000Z", "visitor_id": "v_1005", "url_path": "/api/v1/stream", "status_code": 200, "bytes_sent": 524288, "response_time_ms": 60.4, "edge_location": "fra-02"}
    ]
    with gzip.open(logs_dir / "shard_002.jsonl.gz", "wt", encoding="utf-8") as f:
        for rec in shard2:
            f.write(json.dumps(rec) + "\n")

    print("AtlasCDN test dataset fixtures created successfully under /app/data/")

if __name__ == "__main__":
    main()
