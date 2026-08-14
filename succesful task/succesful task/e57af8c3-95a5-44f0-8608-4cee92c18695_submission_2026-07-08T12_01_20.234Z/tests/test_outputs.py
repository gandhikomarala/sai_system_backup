import json
import shutil
import subprocess
from pathlib import Path


REASON_ALLOWED = "allowed"
REASON_DENIED_BY_EGRESS = "denied_by_egress"
REASON_DENIED_BY_INGRESS = "denied_by_ingress"
REASON_DENIED_BY_BOTH = "denied_by_both"

REPO_ROOT = Path(__file__).resolve().parent.parent
APP_ROOT = Path("/app") if Path("/app").exists() else (REPO_ROOT / "environment" / "app")
FIXTURES_ROOT = Path("/tests/fixtures/config") if Path("/tests/fixtures/config").exists() else (REPO_ROOT / "tests" / "fixtures" / "config")


def run_cli(tmp_path: Path):
    """Run the CLI tool and return the parsed JSON report."""
    app = tmp_path / "app"
    config = tmp_path / "config"
    shutil.copytree(str(APP_ROOT), app)
    shutil.copytree(str(FIXTURES_ROOT), config)
    out = tmp_path / "out" / "netpol-report.json"
    subprocess.run(
        [
            "node",
            str(app / "src" / "cli.js"),
            "--inventory",
            str(config / "inventory.json"),
            "--policies",
            str(config / "policies.json"),
            "--expectations",
            str(config / "expectations.json"),
            "--output",
            str(out),
        ],
        check=True,
    )
    return json.loads(out.read_text())


def chk(report, check_id):
    """Find a check row by its ID in the report."""
    return next(row for row in report["checks"] if row["id"] == check_id)


def matrix(report, src, dst):
    """Find an exposure matrix row by source and destination namespace."""
    return next(row for row in report["exposure_matrix"] if row["source_namespace"] == src and row["destination_namespace"] == dst)


def ns(report, namespace):
    """Find a namespace summary row by namespace name."""
    return next(row for row in report["namespace_summary"] if row["namespace"] == namespace)


def test_top_level_key_order(tmp_path):
    """Verify that the report has the correct top-level key ordering."""
    assert list(run_cli(tmp_path).keys()) == ["checks", "exposure_matrix", "namespace_summary", "summary"]


def test_check_ids_are_sorted_and_invalid_expectations_removed(tmp_path):
    """Verify that check IDs are sorted and invalid expectations are removed."""
    assert [row["id"] for row in run_cli(tmp_path)["checks"]] == [f"c{i:02d}" for i in range(1, 19)]


def test_named_port_allows_api_to_db(tmp_path):
    """Verify that named port allows API to DB connection."""
    row = chk(run_cli(tmp_path), "c01")
    assert row["actual"] is True
    assert row["matched_policies"] == ["prod/api-egress", "prod/db-ingress"]


def test_protocol_mismatch_denied_by_both_directions(tmp_path):
    """Verify that protocol mismatch is denied by both ingress and egress."""
    row = chk(run_cli(tmp_path), "c02")
    assert row["actual"] is False
    assert row["reason"] == REASON_DENIED_BY_BOTH

def test_allowed_checks_use_allowed_reason(tmp_path):
    """Verify that all allowed checks use the 'allowed' reason."""
    report = run_cli(tmp_path)
    allowed_ids = ["c01", "c03", "c05", "c08", "c10", "c12", "c14"]
    assert [row["id"] for row in report["checks"] if row["actual"] is True] == allowed_ids
    for check_id in allowed_ids:
        assert chk(report, check_id)["reason"] == REASON_ALLOWED


def test_namespace_and_pod_selector_combination_allows_dns_udp(tmp_path):
    """Verify that namespace and pod selector combination allows DNS UDP."""
    row = chk(run_cli(tmp_path), "c03")
    assert row["actual"] is True
    assert row["matched_policies"] == ["prod/api-egress", "shared/dns-ingress"]


def test_ipblock_allows_public_ip_but_except_ranges_deny(tmp_path):
    """Verify that ipBlock allows public IP but except ranges deny."""
    report = run_cli(tmp_path)
    assert chk(report, "c05")["actual"] is True
    assert chk(report, "c05")["matched_policies"] == ["prod/api-egress"]
    assert chk(report, "c06")["reason"] == REASON_DENIED_BY_EGRESS
    assert chk(report, "c07")["reason"] == REASON_DENIED_BY_EGRESS


def test_endport_range_allows_cache_6379_but_not_6381(tmp_path):
    """Verify that endPort range allows 6379 but not 6381."""
    report = run_cli(tmp_path)
    assert chk(report, "c08")["actual"] is True
    assert chk(report, "c08")["matched_policies"] == ["prod/worker-egress"]
    assert chk(report, "c09")["actual"] is False
    assert chk(report, "c09")["reason"] == REASON_DENIED_BY_EGRESS


def test_named_http_port_and_combined_peer_allow_gateway_to_api(tmp_path):
    """Verify that named HTTP port and combined peer allow gateway to API."""
    row = chk(run_cli(tmp_path), "c10")
    assert row["actual"] is True
    assert row["matched_policies"] == ["prod/frontend-ingress", "shared/gateway-egress"]


def test_dev_default_deny_ingress_still_blocks_allowed_egress(tmp_path):
    """Verify that dev default deny ingress still blocks allowed egress."""
    row = chk(run_cli(tmp_path), "c11")
    assert row["actual"] is False
    assert row["reason"] == REASON_DENIED_BY_INGRESS
    assert row["matched_policies"] == ["shared/gateway-egress"]


def test_match_expressions_and_named_metrics_port_allow_prometheus_to_api(tmp_path):
    """Verify that matchExpressions and named metrics port allow Prometheus to API."""
    row = chk(run_cli(tmp_path), "c12")
    assert row["actual"] is True
    assert row["matched_policies"] == ["observability/prometheus-egress", "prod/metrics-scrape-ingress"]


def test_named_port_must_exist_on_destination(tmp_path):
    """Verify that named port must exist on destination pod."""
    row = chk(run_cli(tmp_path), "c13")
    assert row["actual"] is False
    assert row["reason"] == REASON_DENIED_BY_BOTH


def test_pod_selector_without_namespace_selector_is_same_namespace_only(tmp_path):
    """Verify that podSelector without namespaceSelector is same-namespace only."""
    row = chk(run_cli(tmp_path), "c15")
    assert row["source"] == "dev/api"
    assert row["destination"] == "prod/db"
    assert row["actual"] is False
    assert row["reason"] == REASON_DENIED_BY_BOTH


def test_external_sources_do_not_match_namespace_selectors(tmp_path):
    """Verify that external sources do not match namespace selectors."""
    report = run_cli(tmp_path)
    assert chk(report, "c17")["reason"] == REASON_DENIED_BY_INGRESS
    assert chk(report, "c18")["reason"] == REASON_DENIED_BY_INGRESS


def test_exposure_matrix_exact_values(tmp_path):
    """Verify that exposure matrix has exact expected values."""
    report = run_cli(tmp_path)
    assert matrix(report, "prod", "prod") == {"source_namespace": "prod", "destination_namespace": "prod", "checks": 5, "allowed": 3, "denied": 2}
    assert matrix(report, "prod", "external") == {"source_namespace": "prod", "destination_namespace": "external", "checks": 3, "allowed": 1, "denied": 2}
    assert matrix(report, "observability", "prod") == {"source_namespace": "observability", "destination_namespace": "prod", "checks": 2, "allowed": 1, "denied": 1}


def test_namespace_summary_exact_values(tmp_path):
    """Verify that namespace summary has exact expected values."""
    assert run_cli(tmp_path)["namespace_summary"] == [
        {"namespace": "dev", "checks": 1, "pass": 1, "fail": 0, "allowed": 0, "denied": 1},
        {"namespace": "external", "checks": 3, "pass": 3, "fail": 0, "allowed": 1, "denied": 2},
        {"namespace": "prod", "checks": 11, "pass": 11, "fail": 0, "allowed": 5, "denied": 6},
        {"namespace": "shared", "checks": 3, "pass": 3, "fail": 0, "allowed": 1, "denied": 2},
    ]


def test_summary_exact_values(tmp_path):
    """Verify that summary object has exact expected values."""
    assert run_cli(tmp_path)["summary"] == {
        "checks": 18,
        "pass": 18,
        "fail": 0,
        "allowed": 7,
        "denied": 11,
        "invalid_items": 6,
        "namespaces": 4,
        "pods": 8,
        "policies": 9,
        "external_checks": 5,
    }


def test_output_key_order(tmp_path):
    """Verify that all output rows have correct key ordering."""
    report = run_cli(tmp_path)
    for row in report["checks"]:
        assert list(row.keys()) == ["id", "source", "destination", "port", "protocol", "expected", "actual", "status", "reason", "matched_policies"]
    for row in report["exposure_matrix"]:
        assert list(row.keys()) == ["source_namespace", "destination_namespace", "checks", "allowed", "denied"]
    for row in report["namespace_summary"]:
        assert list(row.keys()) == ["namespace", "checks", "pass", "fail", "allowed", "denied"]


def test_outputs_are_sorted(tmp_path):
    """Verify that all outputs are properly sorted."""
    report = run_cli(tmp_path)
    assert [row["id"] for row in report["checks"]] == sorted(row["id"] for row in report["checks"])
    matrix_keys = [(row["source_namespace"], row["destination_namespace"]) for row in report["exposure_matrix"]]
    assert matrix_keys == sorted(matrix_keys)
    assert [row["namespace"] for row in report["namespace_summary"]] == sorted(row["namespace"] for row in report["namespace_summary"])


def test_json_is_deterministic_between_runs(tmp_path):
    """Verify that JSON output is deterministic across multiple runs."""
    assert run_cli(tmp_path / "first") == run_cli(tmp_path / "second")


if __name__ == "__main__":
    import inspect
    import sys
    import tempfile
    import time
    import traceback

    tests = sorted(
        (name, fn)
        for name, fn in globals().items()
        if name.startswith("test_") and callable(fn)
    )
    results = []
    started = time.perf_counter()

    for name, fn in tests:
        test_started = time.perf_counter()
        status = "passed"
        message = ""
        try:
            with tempfile.TemporaryDirectory(prefix=f"{name}_") as tmp:
                params = inspect.signature(fn).parameters
                if "tmp_path" in params:
                    fn(Path(tmp))
                else:
                    fn()
            print(f"PASS {name}")
        except Exception as exc:
            status = "failed"
            message = "".join(traceback.format_exception_only(type(exc), exc)).strip()
            print(f"FAIL {name}")
            traceback.print_exc()
        results.append(
            {
                "name": name,
                "status": status,
                "duration": round(time.perf_counter() - test_started, 6),
                "message": message,
            }
        )

    failed = sum(1 for result in results if result["status"] != "passed")
    ctrf = {
        "results": {
            "tool": {"name": "offline-python-runner"},
            "summary": {
                "tests": len(results),
                "passed": len(results) - failed,
                "failed": failed,
                "pending": 0,
                "skipped": 0,
                "other": 0,
                "start": int(started * 1000),
                "stop": int(time.perf_counter() * 1000),
            },
            "tests": results,
        }
    }
    Path("/logs/verifier").mkdir(parents=True, exist_ok=True)
    Path("/logs/verifier/ctrf.json").write_text(json.dumps(ctrf, indent=2), encoding="utf-8")
    sys.exit(1 if failed else 0)
