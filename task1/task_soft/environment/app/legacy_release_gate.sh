#!/bin/bash
# Legacy release-gate shell script (Reference implementation)
set -euo pipefail

BRANCH="${1:-main}"
TAG="${2:-v1.0.0}"
MANIFEST="${3:-compose.yml}"

echo "Validating release for branch $BRANCH with tag $TAG..."

if [[ "$BRANCH" == "main" && ! "$TAG" =~ ^v ]]; then
    echo "ERROR: Tag on main branch must start with 'v'"
    exit 1
fi

echo "Legacy check completed successfully."
