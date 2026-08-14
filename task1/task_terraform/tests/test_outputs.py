import os
import subprocess
from pathlib import Path

BASE_DIR = Path("/app") if Path("/app").exists() else Path(__file__).resolve().parent.parent / "app"
TESTS_DIR = Path("/tests") if Path("/tests").exists() else Path(__file__).resolve().parent
CORPUS_PLAN = BASE_DIR / "corpus" / "terraform_plan_logs.json"
CORPUS_APPLY = BASE_DIR / "corpus" / "terraform_apply_logs.ndjson"
EDGE_CORPUS = TESTS_DIR / "edge_corpus.ndjson"
GOLDEN = TESTS_DIR / "golden_expected.txt"


def _binary():
    p = BASE_DIR / "paletteops-worker"
    assert p.exists(), (
        "Binary /app/paletteops-worker not found. "
        "Run: cd /app && go build -o paletteops-worker ."
    )
    return p


def _run(binary, plan, apply_log, output):
    return subprocess.run(
        [str(binary), "--corpus", str(plan), "--apply", str(apply_log), "--output", str(output)],
        capture_output=True, text=True, check=False
    )


# -----------------------------------------------------------------------
# Test 1: binary exists and is executable
# -----------------------------------------------------------------------
def test_binary_exists_and_executable():
    """Binary /app/paletteops-worker must exist and be marked executable after go build."""
    b = _binary()
    assert b.exists()
    assert os.access(b, os.X_OK)


# -----------------------------------------------------------------------
# Test 2: main corpus — exact golden snapshot match
# -----------------------------------------------------------------------
def test_main_corpus_matches_golden(tmp_path):
    """Main plan+apply corpus audit report must exactly match the golden snapshot file."""
    b = _binary()
    out = tmp_path / "snapshot.txt"
    res = _run(b, CORPUS_PLAN, CORPUS_APPLY, out)
    assert res.returncode == 0, f"Worker failed:\n{res.stdout}\n{res.stderr}"

    assert out.read_bytes().endswith(b'\n'), "Output must have a trailing newline"
    actual = out.read_text().strip()
    assert GOLDEN.exists(), f"Golden file missing: {GOLDEN}"
    expected = GOLDEN.read_text().strip()
    assert actual == expected, (
        f"Snapshot mismatch.\n--- ACTUAL ---\n{actual}\n--- EXPECTED ---\n{expected}"
    )


# -----------------------------------------------------------------------
# Test 3: edge corpus — boundary conditions and false-positive checks
#   Edge corpus (hidden from agent) exercises:
#     - acl == "public-read-write" (CRITICAL)
#     - public_access_block with ALL four flags false (CRITICAL, not partial)
#     - default_ttl == 86400 exactly (must flag, >= boundary)
#     - noncurrent_days == 91 (must flag, > 90)
#     - partial public_access_block (block_public_acls=true) must NOT flag
#     - default_ttl == 86399 must NOT flag (< 86400)
# -----------------------------------------------------------------------
def test_edge_corpus_boundary_conditions(tmp_path):
    """Edge corpus exercises boundary values: default_ttl==86400 (flag), 86399 (no flag), noncurrent_days==91 (flag), partial access block (no flag)."""
    b = _binary()
    out = tmp_path / "edge.txt"
    # Use edge_corpus as both plan (empty plan) and apply
    empty_plan = tmp_path / "empty.json"
    empty_plan.write_text("[]")
    res = _run(b, empty_plan, EDGE_CORPUS, out)
    assert res.returncode == 0, f"Worker failed on edge corpus:\n{res.stdout}\n{res.stderr}"

    assert out.read_bytes().endswith(b'\n'), "Output must have a trailing newline"
    output = out.read_text()

    resource_ids = [line for line in output.splitlines() if "Resource:" in line]

    # Must flag: acl public-read-write → CRITICAL
    assert any("paletteops-edge-bucket-acl" in line for line in resource_ids), \
        "MISSING: aws_s3_bucket_acl with acl=public-read-write must be flagged"

    # Must flag: all four access block flags false → CRITICAL
    assert any("paletteops-edge-access-block" in line for line in resource_ids), \
        "MISSING: aws_s3_bucket_public_access_block with all flags false must be flagged"

    # Must flag: default_ttl == 86400 exactly (>= 86400 boundary)
    assert any("paletteops-proof-edge-cdn" in line for line in resource_ids), \
        "MISSING: aws_cloudfront_distribution with default_ttl=86400 (exactly >= boundary) must be flagged"

    # Must flag: lifecycle with two non-compliant rules → exactly ONE finding per resource (not two)
    multi_rule_lines = [line for line in resource_ids if "paletteops-multi-rule-lifecycle" in line]
    assert len(multi_rule_lines) == 1, (
        f"WRONG COUNT: paletteops-multi-rule-lifecycle must produce exactly 1 finding (per-resource), "
        f"got {len(multi_rule_lines)}: {multi_rule_lines}"
    )

    # Must NOT flag: partial public_access_block (block_public_acls=true) — only one flag disabled
    assert not any("paletteops-partial-block" in line for line in resource_ids), \
        "FALSE POSITIVE: partial public_access_block (one flag enabled) must NOT be flagged"

    # Must NOT flag: default_ttl == 86399 (just below boundary, < 86400)
    assert not any("paletteops-boundary-cdn" in line for line in resource_ids), \
        "FALSE POSITIVE: cloudfront with default_ttl=86399 (< 86400) must NOT be flagged"

    # Must NOT flag: lifecycle with noncurrent_days == 90 exactly (not > 90)
    assert not any("paletteops-edge-lifecycle-exact90" in line for line in resource_ids), \
        "FALSE POSITIVE: lifecycle with noncurrent_days=90 (not > 90) must NOT be flagged"


# -----------------------------------------------------------------------
# Test 4: apply NDJSON corpus is actually parsed (not silently empty)
# -----------------------------------------------------------------------
def test_apply_corpus_findings_present(tmp_path):
    """Findings from apply NDJSON corpus must appear in the audit report — verifies apply log parser is functional."""
    b = _binary()
    out = tmp_path / "apply.txt"
    res = _run(b, CORPUS_PLAN, CORPUS_APPLY, out)
    assert res.returncode == 0

    assert out.read_bytes().endswith(b'\n'), "Output must have a trailing newline"
    output = out.read_text()
    assert "paletteops-gallery-export-config" in output, \
        "Finding from apply corpus 'paletteops-gallery-export-config' is missing — apply NDJSON parser may be broken"


# -----------------------------------------------------------------------
# Test 5: severity ordering is deterministic
# -----------------------------------------------------------------------
def test_severity_ordering(tmp_path):
    """Findings must be emitted in deterministic severity order: CRITICAL > HIGH > MEDIUM, with exactly 6 total findings."""
    b = _binary()
    out = tmp_path / "order.txt"
    res = _run(b, CORPUS_PLAN, CORPUS_APPLY, out)
    assert res.returncode == 0

    assert out.read_bytes().endswith(b'\n'), "Output must have a trailing newline"
    lines = [line.strip() for line in out.read_text().splitlines() if line.startswith("[")]
    assert len(lines) == 6, f"Expected 6 findings, got {len(lines)}"

    assert lines[0].startswith("[CRITICAL]"), f"pos 0: {lines[0]}"
    assert lines[1].startswith("[CRITICAL]"), f"pos 1: {lines[1]}"
    assert lines[2].startswith("[HIGH]"),     f"pos 2: {lines[2]}"
    assert lines[3].startswith("[HIGH]"),     f"pos 3: {lines[3]}"
    assert lines[4].startswith("[HIGH]"),     f"pos 4: {lines[4]}"
    assert lines[5].startswith("[MEDIUM]"),   f"pos 5: {lines[5]}"
