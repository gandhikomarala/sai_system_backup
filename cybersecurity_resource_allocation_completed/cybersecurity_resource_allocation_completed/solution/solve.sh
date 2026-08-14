#!/bin/bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [ -f "$SCRIPT_DIR/oracle_model.py" ]; then
    python3 "$SCRIPT_DIR/oracle_model.py" || python "$SCRIPT_DIR/oracle_model.py"
elif [ -f "/app/oracle_model.py" ]; then
    python3 /app/oracle_model.py || python /app/oracle_model.py
elif [ -f "solution/oracle_model.py" ]; then
    python3 solution/oracle_model.py || python solution/oracle_model.py
elif [ -f "/app/solution/oracle_model.py" ]; then
    python3 /app/solution/oracle_model.py || python /app/solution/oracle_model.py
else
    python3 oracle_model.py || python oracle_model.py
fi
