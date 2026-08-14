import json
import os
import subprocess

import jsonschema
import pytest


def get_app_dir():
    if os.path.exists("/app"):
        return "/app"
    if os.path.exists("Makefile"):
        return os.path.abspath(".")
    return os.path.abspath("environment/app")

APP_DIR = get_app_dir()
SCHEMA_PATH = os.path.join(APP_DIR, "schemas/formula_reconciliation.schema.json")
BINARY_PATH = os.path.join(APP_DIR, "formula_reconciler")

@pytest.fixture(scope="module", autouse=True)
def ensure_binary_built():
    """Ensure that the C reconciler executable is built before running tests."""
    if not os.path.exists(BINARY_PATH):
        subprocess.run(["make", "-C", APP_DIR], check=True)

def test_binary_exists_and_runs():
    """Verify that the formula_reconciler executable exists and exits non-zero without args."""
    assert os.path.exists(BINARY_PATH), f"Binary not found at {BINARY_PATH}"
    res = subprocess.run([BINARY_PATH], capture_output=True, text=True, check=False)
    assert res.returncode != 0, "Expected non-zero exit code when called without arguments"

def test_wget_dependency_reconciliation():
    """Verify that reconciling wget produces 4 NDJSON lines in strict topological dependency order."""
    res = subprocess.run([BINARY_PATH, "wget"], capture_output=True, text=True, check=True, cwd=APP_DIR)
    assert res.stdout.endswith('\n'), "Output must have a trailing newline"
    lines = [line.strip() for line in res.stdout.strip().split("\n") if line.strip()]
    assert len(lines) == 4, f"Expected 4 lines of NDJSON, got {len(lines)}: {lines}"

    records = [json.loads(line) for line in lines]
    names = [r["formula"] for r in records]

    # Leaf dependencies (openssl, zstd) must appear before curl, which appears before wget
    assert names.index("openssl") < names.index("curl"), "openssl must precede curl in topological order"
    assert names.index("zstd") < names.index("curl"), "zstd must precede curl in topological order"
    assert names.index("curl") < names.index("wget"), "curl must precede wget in topological order"
    assert "wget" in names[-1], "Root formula wget must be the last record"

def test_json_schema_compliance():
    """Verify that every NDJSON output line matches the formula_reconciliation schema."""
    with open(SCHEMA_PATH) as f:
        schema = json.load(f)

    res = subprocess.run([BINARY_PATH, "wget"], capture_output=True, text=True, check=True, cwd=APP_DIR)
    lines = [line.strip() for line in res.stdout.strip().split("\n") if line.strip()]

    for line in lines:
        data = json.loads(line)
        jsonschema.validate(instance=data, schema=schema)
        assert True, "Valid"

def test_sha_mismatch_detection():
    """Verify that wget formula (with mismatched expected SHA) records status MISMATCH."""
    res = subprocess.run([BINARY_PATH, "wget"], capture_output=True, text=True, check=True, cwd=APP_DIR)
    records = [json.loads(line) for line in res.stdout.strip().split("\n") if line.strip()]

    wget_rec = next(r for r in records if "wget" in r["formula"])
    assert "MISMATCH" in wget_rec["status"], f"Expected MISMATCH status for wget, got {wget_rec['status']}"
    assert "sha_mismatch" in wget_rec["drift_reason"], f"Expected sha_mismatch, got {wget_rec['drift_reason']}"

    curl_rec = next(r for r in records if "curl" in r["formula"])
    assert "ALIGNED" in curl_rec["status"], f"Expected ALIGNED status for curl, got {curl_rec['status']}"
    assert "none" in curl_rec["drift_reason"], f"Expected none, got {curl_rec['drift_reason']}"
