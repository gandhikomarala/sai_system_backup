# Reconcile Homebrew Formula API Dependencies with Git Tags in C

This task implements a native C utility `/app/formula_reconciler` that resolves Homebrew dependency closures and reconciles formula metadata against local Git repository tags.

## Core Features
1. **Transitive Dependency Closure & Topological Sorting**:
   - Resolves all runtime and build dependencies of a given root formula.
   - Outputs NDJSON records in strict topological order (leaf nodes before parents).

2. **Git Tag Verification**:
   - Executes `git ls-remote --tags` on local bare Git repositories in `/app/fixtures/repos/<formula>.git`.
   - Matches formula version strings (`vX.Y.Z` or `X.Y.Z`) against Git tag references.

3. **Drift Classification**:
   - Classifies status as `ALIGNED`, `MISMATCH`, or `TAG_MISSING`.
   - Validated against `/app/schemas/formula_reconciliation.schema.json`.

## Verification
Run tests using Pytest:
```bash
python3 -m pytest tests/test_outputs.py -v
```
