# Repair the Concept Drift Detection Pipeline artifact auditor

A Flask service at /app validates concept-drift-detection model
artifacts before they're promoted through seven deployment tiers
(sandbox -> development -> integration -> performance -> canary ->
staging -> production). Submissions are POSTed as JSON to /audit;
the service loads a generated policy manifest, evaluates the artifact
against the target tier's gates, and returns an approval decision with
specific rejection reasons for anything that fails.

The service is currently producing incorrect approval decisions.
QA has observed both false rejections (artifacts that should clearly
pass are being rejected) and is concerned about possible false
approvals. Your job is to make the auditor's decisions consistent with
the authoritative policy.

## What's in this repository

- governance/validation_criteria.txt -- the authoritative validation
  criteria document. This is the source of truth for what each tier
  requires and how boundaries behave. If the code disagrees with this
  document, the document wins.
- model-policies/tier_config.json -- machine-readable tier thresholds,
  consumed by model-policies/policy_generator.py to produce the
  runtime policy manifest at /app/generated/release_policy.json.
- model-policies/deployment_fixture.json -- a sample artifact used by
  the test suite as a baseline.
- app/pipeline.py -- a multi-stage Polars pipeline that scores an
  artifact and evaluates it against tier thresholds.
- app/auditor.py -- orchestrates policy loading, pipeline evaluation,
  lineage/compliance/risk checks, and produces the final decision.
- app/app.py -- the Flask /audit and /health endpoints.
- app/metrics.py -- counters/gauges/structured logging, not
  business logic.

## What "correct" means

An artifact is approved for a tier if and only if it satisfies every
gate the authoritative governance document defines for that tier:
quality score, safety score, drift/deviation rate, artifact staleness
(age), lineage verification and completeness (where required), SLA
tier sufficiency, and risk score ceiling. The document's "VALIDATION
REJECTION IDENTIFIERS" section enumerates the complete, exhaustive set
of reasons a rejection can carry -- there is no rejection reason outside
that list, and every gate the document defines must actually be
enforced.

Pay close attention to the document's stated boundary semantics.

## What you can change

You may modify anything under app/ and model-policies/. Do not
modify governance/validation_criteria.txt (the source of truth you're
matching) or model-policies/deployment_fixture.json or
model-policies/tier_config.json (fixed inputs).

## Verifying your fix

tests/test_suite.py exercises boundary values at every tier, tier
threshold enforcement, lineage/compliance/risk rules, and the HTTP
endpoints. Run it with bash tests/test.sh.
