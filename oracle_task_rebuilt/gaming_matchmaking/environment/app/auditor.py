"""
Matchmaking Rating System Artifact Auditor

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

    if thresholds.get("max_kfactor"):
        k = artifact.get("rating", {}).get("k_factor", 32)
        if k > thresholds["max_kfactor"]:
            reasons.append("kfactor_too_high")

    if thresholds.get("max_decay"):
        decay = artifact.get("rating", {}).get("mmr_decay", 0)
        if decay > 0:
            reasons.append("decay_applied")

    if thresholds.get("max_latency"):
        net = artifact.get("network", {})
        latencies = net.get("region_latencies", [100])
        hmean = len(latencies) / sum(1.0 / l for l in latencies) if latencies else 0
        if hmean > thresholds["max_latency"]:
            reasons.append("latency_too_high")

    if thresholds.get("max_party_bonus"):
        party = artifact.get("matchmaking", {}).get("party_size", 1)
        bonus = 1.0 / (party ** 0.5)
        if bonus > thresholds["max_party_bonus"]:
            reasons.append("party_bonus_too_high")

    if thresholds.get("max_uncertainty"):
        unc = artifact.get("rating", {}).get("uncertainty", 0)
        if unc < thresholds["max_uncertainty"]:
            reasons.append("uncertainty_acceptable")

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
