import json
import os

TRANSACTION_LOG = "/tmp/mlflow_requests.json"

def read_requests():
    if not os.path.exists(TRANSACTION_LOG):
        return []
    with open(TRANSACTION_LOG, "r") as f:
        content = f.read()
    
    assert content.endswith('\n'), "Artifact must have a trailing newline"
    
    reqs = []
    for line in content.split('\n'):
        if line.strip():
            reqs.append(json.loads(line))
    return reqs

def test_run_001_metrics_and_tags():
    """Verify run-001 has exactly 2 metrics (with timestamps) and 2 tags, and drops _worker_id."""
    reqs = read_requests()
    run_reqs = [r for r in reqs if r.get("run_id") == "run-001"]
    
    assert len(run_reqs) == 1, "Expected exactly 1 successful log-batch request for run-001"
    req = run_reqs[0]
    
    metrics = req.get("metrics", [])
    assert len(metrics) == 2, "Expected 2 metrics for run-001"
    m_dict = {m["key"]: m for m in metrics}
    assert m_dict["accuracy"]["timestamp"] == 1690000000000
    
    tags = req.get("tags", [])
    assert len(tags) == 2, "Expected 2 tags for run-001 (metadata _worker_id must be filtered)"
    t_dict = {t["key"]: t["value"] for t in tags}
    assert "model_version" in t_dict
    assert "_worker_id" not in t_dict

def test_run_002_metrics_and_tags():
    """Verify run-002 correctly converts the seconds timestamp to milliseconds, and drops _internal_retry."""
    reqs = read_requests()
    run_reqs = [r for r in reqs if r.get("run_id") == "run-002"]
    
    assert len(run_reqs) == 1, "Expected exactly 1 successful log-batch request for run-002"
    req = run_reqs[0]
    
    metrics = req.get("metrics", [])
    m_dict = {m["key"]: m for m in metrics}
    # Original timestamp was 1690000010 (seconds), must be converted to ms
    assert m_dict["accuracy"]["timestamp"] == 1690000010000
    
    tags = req.get("tags", [])
    assert len(tags) == 3, "Expected 3 tags for run-002"
    t_dict = {t["key"]: t["value"] for t in tags}
    assert "_internal_retry" not in t_dict

def test_run_003_metrics_and_tags():
    """Verify run-003 correctly converts the float timestamp to int milliseconds, and drops _stage."""
    reqs = read_requests()
    run_reqs = [r for r in reqs if r.get("run_id") == "run-003"]
    
    assert len(run_reqs) == 1, "Expected exactly 1 successful log-batch request for run-003"
    req = run_reqs[0]
    
    metrics = req.get("metrics", [])
    m_dict = {m["key"]: m for m in metrics}
    # Original timestamp was 1690000020.123 (float seconds), must be truncated/converted to ms
    assert m_dict["accuracy"]["timestamp"] == 1690000020123
    
    tags = req.get("tags", [])
    assert len(tags) == 1, "Expected 1 tags for run-003"
    t_dict = {t["key"]: t["value"] for t in tags}
    assert "_stage" not in t_dict
