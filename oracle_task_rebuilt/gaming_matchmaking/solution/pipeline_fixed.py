"""
Multi-Stage Polars Pipeline for Artifact Evaluation
"""
from __future__ import annotations
from typing import Any
import polars as pl

def build_frame(artifact: dict[str, Any]) -> pl.LazyFrame:
    evaluation = artifact.get("evaluation", {})
    data = {
        "quality_score": [evaluation.get("quality_score", 0.0)],
        "safety_score": [evaluation.get("safety_score", 0.0)],
        "drift_score": [evaluation.get("drift_score", 0.0)],
        "staleness_days": [artifact.get("model", {}).get("age_days", 0)],
        "lineage_verified": [bool(artifact.get("lineage", {}).get("verified", False))],
        "risk_score": [artifact.get("risk_assessment", {}).get("risk_score", 0.0)],
        "sla_tier": [artifact.get("compliance", {}).get("sla_tier", "bronze")],
    }
    return pl.DataFrame(data).lazy()

def feature_engineering(frame: pl.LazyFrame) -> pl.LazyFrame:
    # composite_score, drift_risk, and freshness are informational
    # classifications surfaced in the response payload for observability
    # dashboards. They are NOT approval gates -- see
    # governance/validation_criteria.txt SECTION 1 for the complete,
    # authoritative list of gates that determine `approved`.
    return frame.with_columns(
        (pl.col("quality_score") * 0.35 + pl.col("safety_score") * 0.30
         + pl.col("drift_score") * 0.20 + pl.lit(0.15)).alias("composite_score"),
        pl.when(pl.col("drift_score") <= 0.03).then(pl.lit("low"))
        .when(pl.col("drift_score") <= 0.10).then(pl.lit("medium"))
        .otherwise(pl.lit("high")).alias("drift_risk"),
        pl.when(pl.col("staleness_days") <= 30).then(pl.lit("fresh"))
        .when(pl.col("staleness_days") <= 90).then(pl.lit("recent"))
        .when(pl.col("staleness_days") <= 180).then(pl.lit("aging"))
        .otherwise(pl.lit("stale")).alias("freshness"),
    )

def evaluate_thresholds(frame: pl.LazyFrame, thresholds: dict[str, Any]) -> pl.LazyFrame:
    min_q = thresholds.get("min_quality_score", 1.0)
    min_s = thresholds.get("min_safety_score", 1.0)
    max_d = thresholds.get("max_drift_score", 0.0)
    max_a = thresholds.get("max_staleness_days", 0)

    # Per governance/validation_criteria.txt: "All threshold boundaries
    # are inclusive. Values exactly at the boundary satisfy the
    # corresponding criterion." -> every comparison here must be <=/>=.
    expressions = [
        (pl.col("quality_score") >= min_q).alias("quality_ok"),
        (pl.col("safety_score") >= min_s).alias("safety_ok"),
        (pl.col("drift_score") <= max_d).alias("drift_ok"),
        (pl.col("staleness_days") <= max_a).alias("staleness_ok"),
    ]

    if thresholds.get("require_verified_lineage", False):
        expressions.append(pl.col("lineage_verified").alias("lineage_ok"))

    evaluated = frame.with_columns(expressions)
    boolean_cols = ["quality_ok", "safety_ok", "drift_ok", "staleness_ok"]
    if thresholds.get("require_verified_lineage", False):
        boolean_cols.append("lineage_ok")

    evaluated = evaluated.with_columns(
        pl.sum_horizontal([pl.col(c).cast(pl.Int32) for c in boolean_cols]).alias("gates_passed"),
        pl.lit(len(boolean_cols)).alias("total_gates"),
    )
    return evaluated

def compute_decision(frame: pl.LazyFrame, thresholds: dict[str, Any], has_lineage: bool) -> pl.LazyFrame:
    # `approved` is derived solely from the documented per-tier gates
    # (gates_passed == total_gates). composite_score/drift_risk/freshness
    # are computed above for observability but must not veto an artifact
    # that already satisfies every documented threshold -- see
    # governance/validation_criteria.txt SECTION 1 "VALIDATION REJECTION
    # IDENTIFIERS" for the exhaustive, authoritative rejection reason set.
    return frame.with_columns(
        (pl.col("gates_passed") == pl.col("total_gates")).alias("thresholds_satisfied"),
        (pl.col("gates_passed") == pl.col("total_gates")).alias("approved"),
    )

def run_pipeline(artifact: dict[str, Any], thresholds: dict[str, Any]) -> dict[str, Any]:
    has_lineage = bool(artifact.get("lineage", {}).get("verified", False))
    frame = build_frame(artifact)
    frame = feature_engineering(frame)
    frame = evaluate_thresholds(frame, thresholds)
    frame = compute_decision(frame, thresholds, has_lineage)
    result = frame.collect().to_dicts()[0]
    return {
        "approved": bool(result["approved"]),
        "composite_score": float(result["composite_score"]),
        "gates_passed": int(result["gates_passed"]),
        "total_gates": int(result["total_gates"]),
        "drift_risk": result["drift_risk"],
        "freshness": result["freshness"],
        "thresholds": {
            "quality_ok": bool(result["quality_ok"]),
            "safety_ok": bool(result["safety_ok"]),
            "drift_ok": bool(result["drift_ok"]),
            "staleness_ok": bool(result["staleness_ok"]),
            "lineage_ok": bool(result.get("lineage_ok", False)),
        },
    }
