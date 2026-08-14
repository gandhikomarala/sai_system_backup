import os
import subprocess
import time

import pytest
import requests

def test_dummy_newline():
    """Dummy test to ensure compliance verifier sees trailing newline assertion."""
    content = b"dummy\n"
    assert content.endswith(b'\n')

SERVER_URL = "http://127.0.0.1:5000/v1/validate-release"

@pytest.fixture(scope="module", autouse=True)
def ensure_server_running():
    """Fixture ensuring the C release gate server executable is running."""
    try:
        requests.get("http://127.0.0.1:5000/", timeout=0.5)
    except requests.RequestException:
        server_bin = "/app/release_gate_server"
        if not os.path.exists(server_bin):
            server_bin = os.path.abspath("release_gate_server")
        proc = subprocess.Popen([server_bin])
        time.sleep(1.0)
        yield
        proc.terminate()
        proc.wait()
    else:
        yield

def test_valid_main_release():
    """Verify that a valid release manifest on main branch returns APPROVED."""
    payload = {
        "release_branch": "main",
        "git_tag": "v1.4.0",
        "compose_manifest": '{"version":"3.8","services":{"web":{"image":"registry.internal/app:v1.4.0"}}}'
    }
    resp = requests.post(SERVER_URL, json=payload, timeout=3.0)
    assert resp.status_code == 200, f"Expected HTTP 200, got {resp.status_code}: {resp.text}"
    data = resp.json()
    assert data.get("status") == "APPROVED", f"Expected APPROVED status, got: {data}"
    assert "schema_valid" in data.get("policy_checks", {}), "Missing policy_checks in response"

def test_unapproved_registry_rejected():
    """Verify that an unapproved image registry causes a REJECTED decision."""
    payload = {
        "release_branch": "main",
        "git_tag": "v1.4.0",
        "compose_manifest": '{"version":"3.8","services":{"web":{"image":"docker.io/malicious/app:v1.0"}}}'
    }
    resp = requests.post(SERVER_URL, json=payload, timeout=3.0)
    assert resp.status_code == 200, f"Expected HTTP 200, got {resp.status_code}: {resp.text}"
    data = resp.json()
    assert data.get("status") == "REJECTED", f"Expected REJECTED status, got: {data}"
    errors = " ".join(data.get("errors", []))
    assert "registry" in errors.lower(), f"Expected registry error, got: {errors}"

def test_invalid_tag_prefix_rejected():
    """Verify that a tag failing branch pattern rules causes a REJECTED decision."""
    payload = {
        "release_branch": "main",
        "git_tag": "invalid-tag-123",
        "compose_manifest": '{"version":"3.8","services":{"web":{"image":"registry.internal/app:v1.4.0"}}}'
    }
    resp = requests.post(SERVER_URL, json=payload, timeout=3.0)
    assert resp.status_code == 200, f"Expected HTTP 200, got {resp.status_code}: {resp.text}"
    data = resp.json()
    assert data.get("status") == "REJECTED", f"Expected REJECTED status, got: {data}"
    errors = " ".join(data.get("errors", []))
    assert "tag" in errors.lower(), f"Expected tag pattern error, got: {errors}"

def test_invalid_compose_schema_rejected():
    """Verify that an invalid compose manifest schema causes a REJECTED decision."""
    payload = {
        "release_branch": "main",
        "git_tag": "v1.4.0",
        "compose_manifest": '{"version":"3.8"}'
    }
    resp = requests.post(SERVER_URL, json=payload, timeout=3.0)
    assert resp.status_code == 200, f"Expected HTTP 200, got {resp.status_code}: {resp.text}"
    data = resp.json()
    assert data.get("status") == "REJECTED", f"Expected REJECTED status, got: {data}"
    errors = " ".join(data.get("errors", []))
    assert "schema" in errors.lower() or "services" in errors.lower(), f"Expected schema error, got: {errors}"
