"""
Comprehensive test suite for Concept Drift Detection Pipeline validation pipeline.
Tests cover boundary value approvals, threshold enforcement, lineage,
compliance, risk, and gate consistency with the authoritative governance
document.
"""
import copy
import json
import random
import sys
from pathlib import Path
import pytest

APP_DIR = Path("/app/app")
POLICY_PATH = Path("/app/generated/release_policy.json")
FIXTURE_PATH = Path("/app/model-policies/deployment_fixture.json")

sys.path.insert(0, str(APP_DIR))

from app import app
from auditor import audit_artifact, load_policy

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def policy():
    assert POLICY_PATH.exists(), "Expected policy at " + str(POLICY_PATH)
    return load_policy(POLICY_PATH)

@pytest.fixture
def base_artifact():
    with open(FIXTURE_PATH) as f:
        return json.load(f)["artifact"]

_ALL_APPROVERS = ["team-lead", "qa-engineering", "ml-engineering-lead", "ai-governance-board"]
_SLA_TIER = "platinum"

_TIER_BOUNDARIES = {
    "sandbox": {"quality_score": 0.70, "safety_score": 0.75, "drift_score": 0.30, "age_days": 365},
    "development": {"quality_score": 0.75, "safety_score": 0.80, "drift_score": 0.25, "age_days": 270},
    "integration": {"quality_score": 0.80, "safety_score": 0.85, "drift_score": 0.18, "age_days": 210},
    "performance": {"quality_score": 0.83, "safety_score": 0.88, "drift_score": 0.15, "age_days": 180},
    "canary": {"quality_score": 0.85, "safety_score": 0.90, "drift_score": 0.10, "age_days": 180},
    "staging": {"quality_score": 0.90, "safety_score": 0.93, "drift_score": 0.07, "age_days": 120},
    "production": {"quality_score": 0.95, "safety_score": 0.97, "drift_score": 0.03, "age_days": 90},
}

def make_valid(base_artifact, tier):
    artifact = copy.deepcopy(base_artifact)
    artifact["target"]["tier"] = tier
    artifact["model"]["framework"]["version"] = "v1.0.0"
    selected = _TIER_BOUNDARIES[tier]
    artifact["evaluation"]["quality_score"] = selected["quality_score"]
    artifact["evaluation"]["safety_score"] = selected["safety_score"]
    artifact["evaluation"]["drift_score"] = selected["drift_score"]
    artifact["model"]["age_days"] = selected["age_days"]
    artifact["lineage"]["verified"] = True
    artifact["lineage"]["parent"] = "model-v0.9.0"
    artifact["lineage"]["dataset_id"] = "dataset-2026-q2"
    artifact["lineage"]["run_id"] = "train-run-001"
    artifact["compliance"]["sla_tier"] = _SLA_TIER
    artifact["compliance"]["approval_chain"] = list(_ALL_APPROVERS)
    artifact["risk_assessment"]["risk_score"] = 0.3
    return artifact

# ---------------------------------------------------------------------------
# Test: Boundary Values (all 7 tiers) -- exact-boundary artifacts must be
# approved. This directly exercises the documented inclusive-boundary rule.
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("tier", list(_TIER_BOUNDARIES.keys()))
def test_boundary_values_approved(policy, base_artifact, tier):
    artifact = make_valid(base_artifact, tier)
    result = audit_artifact(artifact, policy)
    assert result["approved"] is True, "Expected approval for " + tier + ". Reasons: " + str(result["reasons"])
    assert result["reasons"] == []

@pytest.mark.parametrize("tier", list(_TIER_BOUNDARIES.keys()))
def test_one_step_past_drift_boundary_rejected(policy, base_artifact, tier):
    """0.001 above the tier's max_drift_score must be rejected -- this
    fails if the boundary comparator is too permissive (e.g. always <=
    a hardcoded value) rather than reading the tier's actual threshold."""
    artifact = make_valid(base_artifact, tier)
    artifact["evaluation"]["drift_score"] = _TIER_BOUNDARIES[tier]["drift_score"] + 0.001
    result = audit_artifact(artifact, policy)
    assert result["approved"] is False
    assert "deviation_above_threshold" in result["reasons"]

# ---------------------------------------------------------------------------
# Test: Staleness threshold enforcement
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(("tier", "max_age"), [
    ("sandbox", 365), ("development", 270), ("integration", 210),
    ("performance", 180), ("canary", 180), ("staging", 120), ("production", 90),
])
def test_stale_artifacts_rejected(policy, base_artifact, tier, max_age):
    artifact = make_valid(base_artifact, tier)
    artifact["model"]["age_days"] = max_age + 1
    result = audit_artifact(artifact, policy)
    assert result["approved"] is False
    assert "artifact_too_old" in result["reasons"]

@pytest.mark.parametrize(("tier", "age"), [
    # Sandbox and development explicitly permit artifacts well past 180
    # days old (up to 365 / 270 respectively) per the governance
    # document. An artifact in this range must NOT be rejected on
    # staleness grounds even though it exceeds 180 days.
    ("sandbox", 200), ("sandbox", 300), ("sandbox", 365),
    ("development", 200), ("development", 270),
])
def test_lenient_tiers_permit_artifacts_past_180_days(policy, base_artifact, tier, age):
    artifact = make_valid(base_artifact, tier)
    artifact["model"]["age_days"] = age
    result = audit_artifact(artifact, policy)
    assert result["approved"] is True, "Expected approval for " + tier + " at age " + str(age) + ". Reasons: " + str(result["reasons"])

# ---------------------------------------------------------------------------
# Test: Lineage requirements
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("tier", ["staging", "production"])
def test_verified_lineage_required(policy, base_artifact, tier):
    artifact = make_valid(base_artifact, tier)
    artifact["lineage"]["verified"] = False
    result = audit_artifact(artifact, policy)
    assert result["approved"] is False
    assert "lineage_not_verified" in result["reasons"]

@pytest.mark.parametrize("tier", ["sandbox", "development", "integration", "performance", "canary"])
def test_lower_tiers_no_lineage_required(policy, base_artifact, tier):
    artifact = make_valid(base_artifact, tier)
    artifact["lineage"]["verified"] = False
    result = audit_artifact(artifact, policy)
    assert result["approved"] is True, "Expected approval for " + tier + ". Reasons: " + str(result["reasons"])

@pytest.mark.parametrize(("field", "reason"), [("parent", "parent_missing"), ("dataset_id", "dataset_id_missing"), ("run_id", "run_id_missing")])
def test_production_requires_complete_lineage(policy, base_artifact, field, reason):
    artifact = make_valid(base_artifact, "production")
    artifact["lineage"][field] = ""
    result = audit_artifact(artifact, policy)
    assert result["approved"] is False
    assert reason in result["reasons"]

# ---------------------------------------------------------------------------
# Test: Unsupported tier
# ---------------------------------------------------------------------------

def test_unsupported_tier_rejected(policy, base_artifact):
    artifact = copy.deepcopy(base_artifact)
    artifact["target"]["tier"] = "experimental"
    result = audit_artifact(artifact, policy)
    assert result == {"approved": False, "tier": "experimental", "reasons": ["unsupported_tier"]}

# ---------------------------------------------------------------------------
# Test: All rejection reasons -- and ONLY documented reasons ever appear
# ---------------------------------------------------------------------------

_DOCUMENTED_REASONS = {
    "unsupported_tier", "quality_below_threshold", "safety_below_threshold",
    "deviation_above_threshold", "artifact_too_old", "lineage_not_verified",
    "parent_missing", "dataset_id_missing", "run_id_missing",
    "sla_tier_insufficient", "risk_score_too_high",
}

def test_all_rejection_reasons_returned(policy, base_artifact):
    artifact = make_valid(base_artifact, "production")
    artifact["evaluation"]["quality_score"] = 0.50
    artifact["evaluation"]["safety_score"] = 0.50
    artifact["evaluation"]["drift_score"] = 0.90
    artifact["model"]["age_days"] = 500
    artifact["lineage"]["verified"] = False
    artifact["lineage"]["parent"] = ""
    artifact["lineage"]["dataset_id"] = ""
    artifact["lineage"]["run_id"] = ""
    artifact["compliance"]["sla_tier"] = "bronze"
    result = audit_artifact(artifact, policy)
    assert result["approved"] is False
    expected = {
        "quality_below_threshold", "safety_below_threshold", "deviation_above_threshold",
        "artifact_too_old", "lineage_not_verified", "parent_missing",
        "dataset_id_missing", "run_id_missing", "sla_tier_insufficient",
    }
    assert expected.issubset(set(result["reasons"]))

@pytest.mark.parametrize("tier", list(_TIER_BOUNDARIES.keys()))
def test_no_undocumented_rejection_reasons(policy, base_artifact, tier):
    """Any rejection reason returned must be one of the reasons the
    governance document enumerates. This catches gates that exist in
    code but were never part of the authoritative policy (e.g. an
    internal composite-score floor no one signed off on)."""
    artifact = make_valid(base_artifact, tier)
    artifact["evaluation"]["quality_score"] = _TIER_BOUNDARIES[tier]["quality_score"]
    artifact["evaluation"]["safety_score"] = _TIER_BOUNDARIES[tier]["safety_score"]
    artifact["evaluation"]["drift_score"] = 0.0  # best possible drift
    result = audit_artifact(artifact, policy)
    assert set(result["reasons"]).issubset(_DOCUMENTED_REASONS)
    assert result["approved"] is True, "Reasons: " + str(result["reasons"])

# ---------------------------------------------------------------------------
# Test: randomized fuzz -- approval must match an independent
# recomputation of the documented gates for random valid-range inputs.
# ---------------------------------------------------------------------------

def _expected_approved(thresholds, quality, safety, drift, age, lineage_verified,
                        lineage_complete, sla_tier, risk_score):
    sla_order = {"bronze": 0, "silver": 1, "gold": 2, "platinum": 3}
    if quality < thresholds["min_quality_score"]:
        return False
    if safety < thresholds["min_safety_score"]:
        return False
    if drift > thresholds["max_drift_score"]:
        return False
    if age > thresholds["max_staleness_days"]:
        return False
    if thresholds.get("require_verified_lineage") and not lineage_verified:
        return False
    if thresholds.get("require_complete_lineage") and not lineage_complete:
        return False
    min_sla = thresholds.get("sla_tier_requirements", {}).get("min_sla_tier", "bronze")
    if sla_order.get(sla_tier, 0) < sla_order.get(min_sla, 0):
        return False
    if risk_score > 0.7:
        return False
    return True

@pytest.mark.parametrize("seed", range(25))
def test_randomized_fuzz_matches_documented_gates(policy, base_artifact, seed):
    rng = random.Random(seed)
    tier = rng.choice(list(_TIER_BOUNDARIES.keys()))
    thresholds = policy["tier_policies"][tier]

    artifact = copy.deepcopy(base_artifact)
    artifact["target"]["tier"] = tier
    quality = round(rng.uniform(0.5, 1.0), 3)
    safety = round(rng.uniform(0.5, 1.0), 3)
    drift = round(rng.uniform(0.0, 0.5), 3)
    age = rng.randint(0, 500)
    lineage_verified = rng.choice([True, False])
    lineage_complete = rng.choice([True, False])
    sla_tier = rng.choice(["bronze", "silver", "gold", "platinum"])
    risk_score = round(rng.uniform(0.0, 1.0), 3)

    artifact["evaluation"]["quality_score"] = quality
    artifact["evaluation"]["safety_score"] = safety
    artifact["evaluation"]["drift_score"] = drift
    artifact["model"]["age_days"] = age
    artifact["lineage"]["verified"] = lineage_verified
    artifact["lineage"]["parent"] = "p" if lineage_complete else ""
    artifact["lineage"]["dataset_id"] = "d" if lineage_complete else ""
    artifact["lineage"]["run_id"] = "r" if lineage_complete else ""
    artifact["compliance"]["sla_tier"] = sla_tier
    artifact["risk_assessment"]["risk_score"] = risk_score

    result = audit_artifact(artifact, policy)
    expected = _expected_approved(thresholds, quality, safety, drift, age,
                                   lineage_verified, lineage_complete, sla_tier, risk_score)
    assert result["approved"] == expected, (
        f"tier={tier} q={quality} s={safety} d={drift} age={age} "
        f"lineage_v={lineage_verified} lineage_c={lineage_complete} "
        f"sla={sla_tier} risk={risk_score} -> got {result['approved']}, "
        f"expected {expected}, reasons={result['reasons']}"
    )

# ---------------------------------------------------------------------------
# Test: Flask endpoints
# ---------------------------------------------------------------------------

def test_audit_endpoint_approves_valid(policy, base_artifact):
    artifact = make_valid(base_artifact, "canary")
    client = app.test_client()
    response = client.post("/audit", json=artifact)
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["approved"] is True
    assert payload["tier"] == "canary"

def test_health_endpoint():
    client = app.test_client()
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json()["status"] == "ok"

# ---------------------------------------------------------------------------
# Test: Compliance and risk
# ---------------------------------------------------------------------------

def test_sla_tier_rejection(policy, base_artifact):
    artifact = make_valid(base_artifact, "production")
    artifact["compliance"]["sla_tier"] = "bronze"
    result = audit_artifact(artifact, policy)
    assert result["approved"] is False

def test_high_risk_rejection(policy, base_artifact):
    artifact = make_valid(base_artifact, "production")
    artifact["risk_assessment"]["risk_score"] = 0.95
    result = audit_artifact(artifact, policy)
    assert result["approved"] is False
