import gzip
import json
import os

fixtures_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "fixtures"))
shards_dir = os.path.join(fixtures_dir, "log_shards")
os.makedirs(shards_dir, exist_ok=True)

shard1_events = [
    {"session_id": "session_001", "stage": "resolve", "package": "express@4.18.2", "timestamp": 1000},
    {"session_id": "session_001", "stage": "cache_hit", "package": "express@4.18.2", "timestamp": 1050},
    {"session_id": "session_001", "stage": "resolve", "package": "lodash@4.17.21", "timestamp": 1010},
    {"session_id": "session_002", "stage": "resolve", "package": "react@18.2.0", "timestamp": 2000},
]

shard2_events = [
    {"session_id": "session_001", "stage": "fetch", "package": "lodash@4.17.21", "timestamp": 1200},
    {"session_id": "session_001", "stage": "lifecycle_start", "script": "build", "timestamp": 1250},
    {"session_id": "session_001", "stage": "lifecycle_end", "script": "build", "exit_code": 0, "timestamp": 1400},
    # Duplicate event to test deduplication
    {"session_id": "session_001", "stage": "resolve", "package": "express@4.18.2", "timestamp": 1000},
    {"session_id": "session_002", "stage": "cache_hit", "package": "react@18.2.0", "timestamp": 2020},
    {"session_id": "session_002", "stage": "lifecycle_start", "script": "postinstall", "timestamp": 2050},
    {"session_id": "session_002", "stage": "lifecycle_end", "script": "postinstall", "exit_code": 1, "timestamp": 2100},
]

with gzip.open(os.path.join(shards_dir, "shard_01.ndjson.gz"), "wt") as f:
    for ev in shard1_events:
        f.write(json.dumps(ev) + "\n")

with gzip.open(os.path.join(shards_dir, "shard_02.ndjson.gz"), "wt") as f:
    for ev in shard2_events:
        f.write(json.dumps(ev) + "\n")
    f.write('{"session_id": "session_003", "stage": "resolv\n')  # Truncated line

golden_summary = [
    {
        "session_id": "session_001",
        "package_count": 2,
        "cache_hit_rate": 0.5,
        "total_duration_ms": 400,
        "has_failed_lifecycle": False,
        "status": "SUCCESS"
    },
    {
        "session_id": "session_002",
        "package_count": 1,
        "cache_hit_rate": 1.0,
        "total_duration_ms": 100,
        "has_failed_lifecycle": True,
        "status": "FAILED"
    }
]

with open(os.path.join(fixtures_dir, "golden_summary.json"), "w") as f:
    json.dump(golden_summary, f, indent=2)

print("Log shards and golden summary created successfully")
