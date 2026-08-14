#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

set +e

# Build environment (docker is optional in this execution sandbox)
if command -v docker >/dev/null 2>&1; then
  docker build -t prismserve-admission:local -f environment/Dockerfile .
  docker run --rm prismserve-admission:local bash -lc "./solution/solve.sh"
else
  # Fallback: run directly on host
  python -m pip install --no-cache-dir -r requirements.txt
  # Ensure opa exists if possible
  if ! command -v opa >/dev/null 2>&1; then
    echo "WARNING: opa binary not found; tests may fail unless runner provides opa."
  fi
  python src/worker_harness.py
  python tests/test_outputs.py
fi


