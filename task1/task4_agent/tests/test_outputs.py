import os
import subprocess
import time
from pathlib import Path

import pytest
import requests

BASE_DIR = Path("/app") if Path("/app").exists() else Path(__file__).resolve().parent.parent / "app"

@pytest.fixture(scope="module")
def start_fastify_server():
    """Fixture to start the Fastify server before running API tests."""
    proc = subprocess.Popen(
        ["node", str(BASE_DIR / "src" / "server.js")],
        cwd=str(BASE_DIR),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )
    url = "http://127.0.0.1:3000/admission/verify"
    for _ in range(30):
        try:
            r = requests.post(url, json={"ping": True}, timeout=1)
            if r.status_code in [200, 400, 422]:
                break
        except requests.exceptions.RequestException:
            time.sleep(0.2)
    yield "http://127.0.0.1:3000"
    proc.terminate()
    proc.wait()

def test_api_valid_container_spec(start_fastify_server):
    """Test that a valid container spec with signed tag and matching layers is accepted."""
    url = f"{start_fastify_server}/admission/verify"
    payload = {
        "request_id": "test-req-valid",
        "container_spec": {
            "image": "registry.internal/app:v1.2.0",
            "tag": "v1.2.0",
            "digest": "sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
            "layer_digests": ["sha256:layer100", "sha256:layer101"]
        }
    }
    r = requests.post(url, json=payload)
    assert r.status_code == 200, f"Expected 200, got {r.status_code}: {r.text}"
    data = r.json()
    assert "ACCEPTED" in str(data.get("status", ""))
    assert "test-req-valid" in str(data.get("request_id", ""))
    assert "graphviz_plain" in data
    assert "VALID_SIGNATURE" in data.get("graphviz_plain", "")
    assert "MATCH" in data.get("graphviz_plain", "")
    assert "HOOKS_PASSED" in data.get("graphviz_plain", "")

def test_api_unsigned_tag_rejected(start_fastify_server):
    """Test that an unsigned or forged tag is rejected with status 422 and UNSIGNED_TAG."""
    url = f"{start_fastify_server}/admission/verify"
    payload = {
        "request_id": "test-req-unsigned",
        "container_spec": {
            "image": "registry.internal/app:v1.2.1-forged",
            "tag": "v1.2.1-forged",
            "digest": "sha256:bad1111111111111111111111111111111111111111111111111111111111111",
            "layer_digests": ["sha256:badlayer"]
        }
    }
    r = requests.post(url, json=payload)
    assert r.status_code == 422, f"Expected 422, got {r.status_code}: {r.text}"
    data = r.json()
    assert "REJECTED" in str(data.get("status", ""))
    assert "UNSIGNED_TAG" in str(data.get("reason", ""))
    assert "INVALID_SIGNATURE" in data.get("graphviz_plain", "")

def test_api_revoked_signer_rejected(start_fastify_server):
    """Test that a tag signed by a revoked key fingerprint is rejected with KEY_REVOKED."""
    url = f"{start_fastify_server}/admission/verify"
    payload = {
        "request_id": "test-req-revoked",
        "container_spec": {
            "image": "registry.internal/app:v1.1.9-revoked",
            "tag": "v1.1.9-revoked",
            "digest": "sha256:7777777777777777777777777777777777777777777777777777777777777777",
            "layer_digests": ["sha256:layer001"]
        }
    }
    r = requests.post(url, json=payload)
    assert r.status_code == 422, f"Expected 422, got {r.status_code}: {r.text}"
    data = r.json()
    assert "REJECTED" in str(data.get("status", ""))
    assert "KEY_REVOKED" in str(data.get("reason", ""))
    assert "REVOKED_SIGNATURE" in data.get("graphviz_plain", "")

def test_api_manifest_digest_mismatch_rejected(start_fastify_server):
    """Test that top-level manifest digest mismatch triggers status 422 and DIGEST_MISMATCH."""
    url = f"{start_fastify_server}/admission/verify"
    payload = {
        "request_id": "test-req-bad-digest",
        "container_spec": {
            "image": "registry.internal/app:v1.2.0",
            "tag": "v1.2.0",
            "digest": "sha256:0000000000000000000000000000000000000000000000000000000000000000",
            "layer_digests": ["sha256:layer100", "sha256:layer101"]
        }
    }
    r = requests.post(url, json=payload)
    assert r.status_code == 422, f"Expected 422, got {r.status_code}: {r.text}"
    data = r.json()
    assert "REJECTED" in str(data.get("status", ""))
    assert "DIGEST_MISMATCH" in str(data.get("reason", ""))

def test_api_layer_digest_mismatch_rejected(start_fastify_server):
    """Test that image layer digest array mismatch triggers status 422 and LAYER_DIGEST_MISMATCH."""
    url = f"{start_fastify_server}/admission/verify"
    payload = {
        "request_id": "test-req-bad-layer",
        "container_spec": {
            "image": "registry.internal/app:v1.2.0",
            "tag": "v1.2.0",
            "digest": "sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
            "layer_digests": ["sha256:layer100", "sha256:forgedlayer"]
        }
    }
    r = requests.post(url, json=payload)
    assert r.status_code == 422, f"Expected 422, got {r.status_code}: {r.text}"
    data = r.json()
    assert "REJECTED" in str(data.get("status", ""))
    assert "LAYER_DIGEST_MISMATCH" in str(data.get("reason", ""))

def test_api_missing_hooks_rejected(start_fastify_server):
    """Test that missing or non-executable repository hooks trigger status 422 and MISSING_HOOKS."""
    hook_path = BASE_DIR / "hooks" / "pre-receive"
    orig_mode = hook_path.stat().st_mode if hook_path.exists() else None
    try:
        if hook_path.exists():
            os.chmod(hook_path, 0o644)
        
        url = f"{start_fastify_server}/admission/verify"
        payload = {
            "request_id": "test-req-no-hook",
            "container_spec": {
                "image": "registry.internal/app:v1.2.0",
                "tag": "v1.2.0",
                "digest": "sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
                "layer_digests": ["sha256:layer100", "sha256:layer101"]
            }
        }
        r = requests.post(url, json=payload)
        assert r.status_code == 422, f"Expected 422, got {r.status_code}: {r.text}"
        data = r.json()
        assert "REJECTED" in str(data.get("status", ""))
        assert "MISSING_HOOKS" in str(data.get("reason", ""))
    finally:
        if hook_path.exists() and orig_mode:
            os.chmod(hook_path, 0o755)

def test_api_malformed_request_body(start_fastify_server):
    """Test that malformed payloads missing required fields return HTTP 400 Bad Request."""
    url = f"{start_fastify_server}/admission/verify"
    payload = {"request_id": "bad-payload"}
    r = requests.post(url, json=payload)
    assert r.status_code == 400, f"Expected 400, got {r.status_code}"

def test_cli_snapshot_generation_and_audit(tmp_path):
    """Test CLI batch mode snapshot generation and deterministic output separator formatting."""
    output_file = tmp_path / "snapshots.plain"
    corpus_file = BASE_DIR / "corpus" / "oci-trust-incident-corpus.json"
    
    cmd = [
        "node", str(BASE_DIR / "src" / "verifier.js"),
        "--corpus", str(corpus_file),
        "--output", str(output_file)
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    assert res.returncode == 0, f"CLI runner failed: {res.stderr}"
    assert output_file.exists()
    content = output_file.read_text()
    assert "incident-001-valid" in content
    assert "incident-002-unsigned" in content
    assert "incident-003-revoked" in content
    assert "incident-004-layer-mismatch" in content
    assert "---" in content
