import os
import re
import json
import gzip
from pathlib import Path
from datetime import datetime, timezone

HEADER_REGEX = re.compile(r"^\[([^\]]+)\]\s+\[([^\]]+)\]\s+(.*)$")
SYS_REGEX = re.compile(r"\bSYS=([A-Za-z0-9_\-]+)")
TRACE_REGEX = re.compile(r"\bTRACE=([A-Za-z0-9_\-]+)")
METRIC_REGEX = re.compile(r"\bMETRIC:([A-Za-z0-9_\-]+)=([^\s]+)")

# PII Patterns
CC_REGEX = re.compile(r"\b(\d{4})[-\s]?(\d{4})[-\s]?(\d{4})[-\s]?(\d{4})\b")
SSN_REGEX = re.compile(r"\b\d{3}-\d{2}-(\d{4})\b")

LEVEL_MAP = {
    "10": "DEBUG",
    "20": "INFO",
    "30": "WARN",
    "40": "ERROR",
    "50": "FATAL",
    "DEBUG": "DEBUG",
    "INFO": "INFO",
    "WARN": "WARN",
    "WARNING": "WARN",
    "ERROR": "ERROR",
    "FATAL": "FATAL"
}

def parse_timestamp(raw_ts: str) -> str:
    # Check epoch ms or epoch s
    if raw_ts.isdigit():
        val = int(raw_ts)
        if val > 100000000000: # millis
            dt = datetime.fromtimestamp(val / 1000.0, tz=timezone.utc)
        else:
            dt = datetime.fromtimestamp(val, tz=timezone.utc)
        return dt.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
    
    # Try ISO formats
    try:
        dt = datetime.fromisoformat(raw_ts)
        if dt.tzinfo is not None:
            dt = dt.astimezone(timezone.utc)
        else:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
    except Exception:
        raise ValueError(f"Invalid timestamp format: {raw_ts}")

def redact_pii(text: str) -> str:
    text = CC_REGEX.sub(r"XXXX-XXXX-XXXX-\4", text)
    text = SSN_REGEX.sub(r"XXX-XX-\1", text)
    return text

def parse_metrics(text: str) -> dict:
    metrics = {}
    for key, val in METRIC_REGEX.findall(text):
        # Convert numeric types
        try:
            if "." in val:
                metrics[key] = float(val)
            else:
                metrics[key] = int(val)
        except ValueError:
            metrics[key] = val
    return metrics

def main():
    input_dir = Path("/app/legacy_logs")
    output_dir = Path("/app/output")
    output_dir.mkdir(parents=True, exist_ok=True)

    log_files = sorted(list(input_dir.glob("*.log")) + list(input_dir.glob("*.log.gz")))

    valid_records = []
    corrupt_records = []

    for file_path in log_files:
        if file_path.suffix == ".gz":
            f = gzip.open(file_path, "rt", encoding="utf-8", errors="replace")
        else:
            f = open(file_path, "r", encoding="utf-8", errors="replace")

        with f:
            current_record = None

            for line in f:
                line_str = line.rstrip("\r\n")
                if not line_str.strip():
                    continue

                # Check if binary/corrupt line
                if "\x00" in line_str or "CORRUPT" in line_str:
                    corrupt_records.append({
                        "raw_record": line_str,
                        "error_reason": "Corrupted or unparseable binary stream"
                    })
                    continue

                match = HEADER_REGEX.match(line_str)
                if match:
                    if current_record:
                        valid_records.append(current_record)
                    
                    raw_ts, raw_level, rest_msg = match.groups()
                    try:
                        norm_ts = parse_timestamp(raw_ts)
                        norm_level = LEVEL_MAP.get(raw_level.upper(), "INFO")
                        
                        sys_match = SYS_REGEX.search(rest_msg)
                        trace_match = TRACE_REGEX.search(rest_msg)
                        
                        system_id = sys_match.group(1) if sys_match else "UNKNOWN"
                        trace_id = trace_match.group(1) if trace_match else None
                        
                        cleaned_msg = redact_pii(rest_msg)
                        metrics = parse_metrics(rest_msg)

                        current_record = {
                            "timestamp": norm_ts,
                            "level": norm_level,
                            "system_id": system_id,
                            "trace_id": trace_id,
                            "message": cleaned_msg,
                            "metrics": metrics
                        }
                    except Exception as e:
                        corrupt_records.append({
                            "raw_record": line_str,
                            "error_reason": str(e)
                        })
                        current_record = None
                else:
                    if current_record:
                        # Multi-line continuation
                        current_record["message"] += "\n" + redact_pii(line_str)
                    else:
                        corrupt_records.append({
                            "raw_record": line_str,
                            "error_reason": "Header timestamp missing"
                        })

            if current_record:
                valid_records.append(current_record)

    # Sort valid records by timestamp ascending
    valid_records.sort(key=lambda x: x["timestamp"])

    # Write migrated_logs.jsonl
    with open(output_dir / "migrated_logs.jsonl", "w", encoding="utf-8") as f:
        for rec in valid_records:
            f.write(json.dumps(rec) + "\n")

    # Write corrupt_records.jsonl
    with open(output_dir / "corrupt_records.jsonl", "w", encoding="utf-8") as f:
        for rec in corrupt_records:
            f.write(json.dumps(rec) + "\n")

    # Summary calculations
    level_counts = {}
    unique_systems = set()
    for rec in valid_records:
        lvl = rec["level"]
        level_counts[lvl] = level_counts.get(lvl, 0) + 1
        if rec["system_id"]:
            unique_systems.add(rec["system_id"])

    summary = {
        "total_input_files": len(log_files),
        "total_processed_records": len(valid_records) + len(corrupt_records),
        "valid_records_count": len(valid_records),
        "corrupt_records_count": len(corrupt_records),
        "level_counts": level_counts,
        "unique_systems": sorted(list(unique_systems))
    }

    with open(output_dir / "migration_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print(f"Migration completed. Valid: {len(valid_records)}, Corrupt: {len(corrupt_records)}")

if __name__ == "__main__":
    main()
