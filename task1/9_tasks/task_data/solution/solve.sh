#!/bin/bash
set -euo pipefail

APP_DIR="/app"
if [ ! -d "/app" ]; then
    APP_DIR="$(cd "$(dirname "$0")/../environment/app" && pwd)"
fi

cat << 'EOF' > "$APP_DIR/telemetry_linkage.py"
import glob
import gzip
import json
import os
from collections import defaultdict

def link_telemetry_shards(shards_dir: str, output_path: str, anomaly_report_path: str) -> None:
    """Links pnpm telemetry log shards into session summaries with anomaly tracking."""
    shard_files = sorted(glob.glob(os.path.join(shards_dir, "*.ndjson.gz")))
    
    sessions = defaultdict(list)
    anomalies = []
    seen_events = set()

    for shard in shard_files:
        try:
            with gzip.open(shard, "rt", encoding="utf-8") as f:
                for line_no, line in enumerate(f, 1):
                    line_str = line.strip()
                    if not line_str:
                        continue
                    try:
                        ev = json.loads(line_str)
                    except (json.JSONDecodeError, ValueError) as e:
                        anomalies.append({
                            "shard": os.path.basename(shard),
                            "line": line_no,
                            "error": "malformed_ndjson",
                            "raw": line_str[:100]
                        })
                        continue

                    session_id = ev.get("session_id")
                    stage = ev.get("stage")
                    timestamp = ev.get("timestamp")

                    if not session_id or not stage:
                        anomalies.append({
                            "shard": os.path.basename(shard),
                            "line": line_no,
                            "error": "missing_required_fields"
                        })
                        continue

                    # Deduplication key
                    ev_key = (session_id, stage, ev.get("package"), ev.get("script"), timestamp)
                    if ev_key in seen_events:
                        continue
                    seen_events.add(ev_key)

                    sessions[session_id].append(ev)
        except Exception as exc:
            anomalies.append({
                "shard": os.path.basename(shard),
                "error": f"file_read_error: {str(exc)}"
            })

    summaries = []
    for s_id in sorted(sessions.keys()):
        ev_list = sessions[s_id]
        packages = set()
        cache_hits = 0
        timestamps = []
        has_failed_lifecycle = False

        for ev in ev_list:
            ts = ev.get("timestamp")
            if ts is not None:
                timestamps.append(ts)

            stage = ev.get("stage")
            pkg = ev.get("package")

            if stage == "resolve" and pkg:
                packages.add(pkg)
            elif stage == "cache_hit":
                cache_hits += 1
            elif stage == "lifecycle_end":
                if ev.get("exit_code", 0) != 0:
                    has_failed_lifecycle = True

        pkg_count = len(packages)
        cache_hit_rate = round(cache_hits / pkg_count, 4) if pkg_count > 0 else 0.0
        duration = (max(timestamps) - min(timestamps)) if timestamps else 0
        status = "FAILED" if has_failed_lifecycle else "SUCCESS"

        summaries.append({
            "session_id": s_id,
            "package_count": pkg_count,
            "cache_hit_rate": cache_hit_rate,
            "total_duration_ms": duration,
            "has_failed_lifecycle": has_failed_lifecycle,
            "status": status
        })

    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(summaries, f, indent=2)

    os.makedirs(os.path.dirname(os.path.abspath(anomaly_report_path)), exist_ok=True)
    with open(anomaly_report_path, "w", encoding="utf-8") as f:
        json.dump(anomalies, f, indent=2)
EOF

echo "Solution applied successfully to $APP_DIR/telemetry_linkage.py"
