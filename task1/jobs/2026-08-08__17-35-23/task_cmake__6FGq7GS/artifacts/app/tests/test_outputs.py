import json
import os
import subprocess

import jsonschema
import pytest


def get_app_dir():
    if os.path.exists("/app"):
        return "/app"
    if os.path.exists("CMakeLists.txt"):
        return os.path.abspath(".")
    return os.path.abspath("environment/app")


APP_DIR = get_app_dir()
BUILD_DIR = os.path.join(APP_DIR, "build")
BINARY_PATH = os.path.join(BUILD_DIR, "polynest_auditor")
SPEC_PATH = os.path.join(APP_DIR, "docs/floorplan_spec.md")
SCHEMA_PATH = os.path.join(APP_DIR, "schemas/audit_report.schema.json")


@pytest.fixture(scope="module", autouse=True)
def ensure_binary_built():
    """Ensure that the C++ auditor executable is built using CMake before running tests."""
    os.makedirs(BUILD_DIR, exist_ok=True)
    if not os.path.exists(BINARY_PATH):
        subprocess.run(["cmake", "-B", BUILD_DIR, "-S", APP_DIR], check=True)
        subprocess.run(["cmake", "--build", BUILD_DIR], check=True)


def test_binary_build_and_execution(tmp_path):
    """Verify that polynest_auditor binary exists and runs cleanly on floorplan_spec.md."""
    assert os.path.exists(BINARY_PATH), f"Binary not found at {BINARY_PATH}"
    out_json = str(tmp_path / "report.json")
    res = subprocess.run([BINARY_PATH, SPEC_PATH, out_json], capture_output=True, text=True, check=False)
    assert res.returncode == 0, f"Execution failed with stderr: {res.stderr}"
    assert os.path.exists(out_json), "Output report.json was not created"


def test_json_schema_compliance(tmp_path):
    """Verify that generated audit report strictly conforms to audit_report.schema.json."""
    out_json = str(tmp_path / "report.json")
    subprocess.run([BINARY_PATH, SPEC_PATH, out_json], check=True)

    with open(out_json) as f:
        data = json.load(f)

    with open(SCHEMA_PATH) as f:
        schema = json.load(f)

    jsonschema.validate(instance=data, schema=schema)


def test_violation_detection_accuracy(tmp_path):
    """Verify accurate detection of outside_boundary and duplicate_vertices violations."""
    out_json = str(tmp_path / "report.json")
    subprocess.run([BINARY_PATH, SPEC_PATH, out_json], check=True)

    with open(out_json) as f:
        report = json.load(f)

    violations = report.get("violations", [])
    poly_ids = [v["polygon_id"] for v in violations]
    v_types = [v["violation_type"] for v in violations]

    assert "zone_spillover" in poly_ids, "Expected outside_boundary violation for zone_spillover"
    assert "zone_dup_vertex" in poly_ids, "Expected duplicate_vertices violation for zone_dup_vertex"
    assert "outside_boundary" in v_types
    assert "duplicate_vertices" in v_types

    # Ensure clean zone has no violations
    assert "zone_clean" not in poly_ids, "zone_clean should not have violations"
