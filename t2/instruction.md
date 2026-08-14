# Task Overview
We implement a hardened admission path for a model-deployment API (PrismServe). The control plane exposes specs for model containers. A background worker currently approves unsigned or under-documented inference container specs.

Your goal is to implement a Rego policy that:
1. Encodes deployment rules scattered through a large incident handbook (in this kata, those rules are represented as policy text/templates within the repo).
2. Verifies OpenSSL attestation status supplied by the worker.
3. Requires live Hugging Face Hub model metadata before approving a spec.
4. Verification runs the worker in one-shot mode against queued promotion requests and compares terminal decisions to CLI output snapshots.

# Repo Layout (required by tests)
- solution/solve.sh
- environment/Dockerfile
- tests/test.sh
- (plus any supporting files you create)

# Expected behavior
`tests/test.sh` is the source of truth. It will:
- Build the environment container.
- Run `solution/solve.sh`.
- Validate policy/admission and output snapshots.

# Implementation guidance
- Use OPA with Rego.
- Implement a small worker harness and CLI snapshot comparison.
- Provide an offline mode fallback for Hugging Face metadata if network is disabled, but prefer live fetch when available.

