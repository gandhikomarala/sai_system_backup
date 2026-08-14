#!/bin/bash

mkdir -p /logs/verifier

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [ -f "/tests/test_outputs.py" ]; then
    TEST_FILE="/tests/test_outputs.py"
elif [ -f "$SCRIPT_DIR/test_outputs.py" ]; then
    TEST_FILE="$SCRIPT_DIR/test_outputs.py"
elif [ -f "tests/test_outputs.py" ]; then
    TEST_FILE="tests/test_outputs.py"
else
    TEST_FILE="test_outputs.py"
fi

python3 -m pytest -o cache_dir=/tmp/pytest_cache --ctrf /logs/verifier/ctrf.json "$TEST_FILE" -rA
RC=$?

if [ $RC -eq 0 ]; then
    echo 1 > /logs/verifier/reward.txt
else
    echo 0 > /logs/verifier/reward.txt
fi

exit 0
