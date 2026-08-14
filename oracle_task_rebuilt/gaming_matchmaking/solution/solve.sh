#!/bin/bash
set -euo pipefail

echo "Applying fix: app/pipeline.py"
echo "  1. evaluate_thresholds(): drift_score comparison changed from"
echo "     '<' to '<=' to match governance doc's stated inclusive"
echo "     boundary semantics."
echo "  2. compute_decision(): 'approved' now derives solely from the"
echo "     documented per-tier gates (gates_passed == total_gates)."
echo "     The undocumented composite_score/drift_risk/freshness gates"
echo "     are retained as informational fields only, since they do"
echo "     not appear in governance/validation_criteria.txt's"
echo "     authoritative gate list."
cp /app/solution/pipeline_fixed.py /app/app/pipeline.py

echo "Regenerating release policy..."
python3 /app/model-policies/policy_generator.py

echo "Done."
