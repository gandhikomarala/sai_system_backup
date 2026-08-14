#!/bin/bash
set -uo pipefail

set -euo pipefail

mkdir -p /logs/verifier

echo "Running PolyNest C++ Polygon Auditor Verifier Tests..."

if python3 -m pytest /app/tests/test_outputs.py -v; then
    echo "VERIFIER SUCCESS"
    echo 1 > /logs/verifier/reward.txt
    exit 0
else
    echo "VERIFIER FAILURE"
    echo 0 > /logs/verifier/reward.txt
    exit 1
fi
