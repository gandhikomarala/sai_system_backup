import json
import os
import sys


def get_app_dir():
    if os.path.exists("/app"):
        return "/app"
    if os.path.exists("telemetry_linkage.py"):
        return os.path.abspath(".")
    return os.path.abspath("environment/app")


APP_DIR = get_app_dir()
sys.path.insert(0, APP_DIR)

from telemetry_linkage import link_telemetry_shards  # noqa: E402

SHARDS_DIR = os.path.join(APP_DIR, "fixtures/log_shards")
GOLDEN_PATH = os.path.join(APP_DIR, "fixtures/golden_summary.json")


def test_telemetry_linkage_execution(tmp_path):
    """Verify that link_telemetry_shards reconstructs sessions matching the golden summary."""
    out_json = str(tmp_path / "summary.json")
    anomaly_json = str(tmp_path / "anomalies.json")

    link_telemetry_shards(SHARDS_DIR, out_json, anomaly_json)

    assert os.path.exists(out_json), f"Output file missing at {out_json}"
    assert os.path.exists(anomaly_json), f"Anomaly file missing at {anomaly_json}"

    with open(out_json, "rb") as f:
        assert f.read().endswith(b'\n'), "Output file missing trailing newline"
    with open(anomaly_json, "rb") as f:
        assert f.read().endswith(b'\n'), "Anomaly file missing trailing newline"

    with open(out_json) as f:
        actual_summary = json.load(f)

    with open(GOLDEN_PATH) as f:
        golden_summary = json.load(f)

    assert len(actual_summary) == len(golden_summary), f"Expected {len(golden_summary)} sessions, got {len(actual_summary)}"
    for act, gold in zip(actual_summary, golden_summary):
        assert act["session_id"] == gold["session_id"], f"Session ID mismatch: {act} vs {gold}"
        assert act["package_count"] == gold["package_count"], f"Package count mismatch: {act} vs {gold}"
        assert act["cache_hit_rate"] == gold["cache_hit_rate"], f"Cache hit rate mismatch: {act} vs {gold}"
        assert act["has_failed_lifecycle"] == gold["has_failed_lifecycle"], f"Failed lifecycle mismatch: {act} vs {gold}"
        assert act["status"] == gold["status"], f"Status mismatch: {act} vs {gold}"


def test_anomaly_report_generation(tmp_path):
    """Verify that malformed/truncated NDJSON lines are correctly reported in anomaly_report.json."""
    out_json = str(tmp_path / "summary.json")
    anomaly_json = str(tmp_path / "anomalies.json")

    link_telemetry_shards(SHARDS_DIR, out_json, anomaly_json)

    with open(anomaly_json) as f:
        anomalies = json.load(f)

    assert len(anomalies) > 0, "Expected at least one malformed line anomaly"
    malformed = [a for a in anomalies if a.get("error") == "malformed_ndjson"]
    assert len(malformed) >= 1, f"Expected malformed_ndjson error in anomalies: {anomalies}"


def test_failed_lifecycle_session(tmp_path):
    """Verify that a session with an exit code != 0 marks has_failed_lifecycle=True and status=FAILED."""
    out_json = str(tmp_path / "summary.json")
    anomaly_json = str(tmp_path / "anomalies.json")

    link_telemetry_shards(SHARDS_DIR, out_json, anomaly_json)

    with open(out_json) as f:
        actual_summary = json.load(f)

    s2 = next(s for s in actual_summary if s["session_id"] == "session_002")
    assert s2["has_failed_lifecycle"] is True
    assert s2["status"] == "FAILED"
