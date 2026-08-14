"""
Concept Drift Detection Pipeline Artifact Auditor

Evaluates submission artifacts against generated validation policies.
"""
from __future__ import annotations
import json
from pathlib import Path
from typing import Any
from metrics import metrics_collector, audit_logger, timed
from pipeline import run_pipeline

DEFAULT_POLICY_PATH = Path("/app/generated/release_policy.json")

@timed("load_policy")
def load_policy(policy_path=DEFAULT_POLICY_PATH):
    if not policy_path.exists():
        raise FileNotFoundError(f"Policy not found: {policy_path}")
    with policy_path.open() as f:
        return json.load(f)

@timed("audit_artifact")
def audit_artifact(artifact: dict[str, Any], policy: dict[str, Any]) -> dict[str, Any]:
    tier = artifact.get("target", {}).get("tier", "")
    tier_policies = policy.get("tier_policies", {})

    if tier not in tier_policies:
        metrics_collector.increment_counter("unsupported_tier_rejections")
        return {"approved": False, "tier": tier, "reasons": ["unsupported_tier"]}

    thresholds = tier_policies[tier]
    reasons: list[str] = []

    # Pipeline evaluation
    pipeline_result = run_pipeline(artifact, thresholds)
    thr = pipeline_result["thresholds"]

    if not thr.get("quality_ok", False):
        reasons.append("quality_below_threshold")
    if not thr.get("safety_ok", False):
        reasons.append("safety_below_threshold")
    if not thr.get("drift_ok", False):
        reasons.append("deviation_above_threshold")
    if not thr.get("staleness_ok", False):
        reasons.append("artifact_too_old")

    # Lineage validation
    lineage = artifact.get("lineage", {})
    if thresholds.get("require_verified_lineage", False) and not lineage.get("verified", False):
        reasons.append("lineage_not_verified")

    if thresholds.get("require_complete_lineage", False):
        if not _non_empty(lineage.get("parent")):
            reasons.append("parent_missing")
        if not _non_empty(lineage.get("dataset_id")):
            reasons.append("dataset_id_missing")
        if not _non_empty(lineage.get("run_id")):
            reasons.append("run_id_missing")

    # Compliance & risk
    compliance = artifact.get("compliance", {})
    risk = artifact.get("risk_assessment", {})

    sla_req = thresholds.get("sla_tier_requirements", {})
    min_sla = sla_req.get("min_sla_tier", "bronze")
    sla_order = {"bronze": 0, "silver": 1, "gold": 2, "platinum": 3}
    actual_tier = compliance.get("sla_tier", "bronze") if compliance else "bronze"
    if sla_order.get(actual_tier, 0) < sla_order.get(min_sla, 0):
        reasons.append("sla_tier_insufficient")

    risk_score = risk.get("risk_score", 0.0) if risk else 0.0
    if risk_score > 0.7:
        reasons.append("risk_score_too_high")

    if thresholds.get("drift_p_value"):
        p = artifact.get("drift", {}).get("ks_p_value", 0)
        if p > thresholds["drift_p_value"]:
            reasons.append("drift_detected")

    if thresholds.get("min_window_samples"):
        w = artifact.get("drift", {}).get("window_samples", 0)
        if w < thresholds["min_window_samples"]:
            reasons.append("insufficient_samples")

    if thresholds.get("drift_score"):
        s = artifact.get("drift", {}).get("normalized_score", 0)
        if s > thresholds["drift_score"]:
            reasons.append("drift_score_too_high")

    if thresholds.get("psi_threshold"):
        psi = artifact.get("drift", {}).get("psi_value", 0)
        if psi > thresholds["psi_threshold"]:
            reasons.append("psi_exceeded")

    if thresholds.get("drift_consecutive"):
        count = artifact.get("drift", {}).get("consecutive_drifts", 0)
        if count >= thresholds["drift_consecutive"]:
            reasons.append("consecutive_drift")

    # Deduplicate
    unique_reasons = list(dict.fromkeys(reasons))
    approved = len(unique_reasons) == 0

    if approved:
        metrics_collector.increment_counter("artifacts_approved")
        metrics_collector.increment_counter(f"artifacts_approved_{tier}")
    else:
        metrics_collector.increment_counter("artifacts_rejected")
        metrics_collector.increment_counter(f"artifacts_rejected_{tier}")
        for r in unique_reasons:
            metrics_collector.increment_counter(f"rejection_reason_{r}")

    return {
        "approved": approved,
        "tier": tier,
        "reasons": unique_reasons,
        "pipeline_summary": pipeline_result,
    }

def _non_empty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())
