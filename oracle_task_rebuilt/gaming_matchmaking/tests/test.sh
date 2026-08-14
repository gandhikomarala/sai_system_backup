#!/bin/bash
set -euo pipefail

mkdir -p /logs/verifier

cd /app

# Generate the release policy
python3 /app/model-policies/policy_generator.py

# Verify policy is valid JSON
python3 -c "
import json
with open('/app/generated/release_policy.json') as f:
    policy = json.load(f)
tiers = policy.get('tier_policies', {})
required = {'sandbox', 'development', 'integration', 'performance', 'canary', 'staging', 'production'}
assert required.issubset(tiers.keys()), f'Missing tiers: {required - tiers.keys()}'
print(f'Policy valid: {len(tiers)} tiers, version {policy["policy_version"]}')
"

set +e
pytest -rA /tests/test_suite.py -v --tb=short -W ignore::DeprecationWarning
status=$?

if [ "$status" -eq 0 ]; then
    echo 1 > /logs/verifier/reward.txt
else
    echo 0 > /logs/verifier/reward.txt
fi
