#!/bin/bash
set -uo pipefail

mkdir -p /logs/verifier
echo "Running Homebrew Formula Reconciliation Verifier Tests..."

python3 -m pytest --ctrf /logs/verifier/ctrf.json /app/tests/test_outputs.py -v
RC=$?

if [ "$RC" -eq 0 ]; then
    echo "VERIFIER SUCCESS"
    echo 1 > /logs/verifier/reward.txt
else
    echo "VERIFIER FAILURE"
    echo 0 > /logs/verifier/reward.txt
fi

exit 0
