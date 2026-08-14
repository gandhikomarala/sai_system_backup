# Migrate Docker Compose Release Validation to a C Service Endpoint

This task involves migrating a legacy shell-based release gate into a native C HTTP microservice backed by SQLite policy tables and JSON Schema validation.

## Environment Overview
- `/app/policy.sqlite`: SQLite database storing release policy rules, allowed image registries, and tag naming conventions.
- `/app/schemas/compose-spec.json`: JSON Schema for validating Docker Compose release manifests.
- `/app/legacy_release_gate.sh`: Legacy shell script reference implementation.
- `/app/src/server.c`: C HTTP server codebase.
- `/app/Makefile`: Build script for compiling `/app/release_gate_server`.

## Solution & Verification
- `solution/solve.sh`: Builds `/app/release_gate_server` with full `/v1/validate-release` support.
- `tests/test_outputs.py`: Runs pytest integration tests verifying C HTTP endpoint responses.
