# Harden Terraform Defaults in a Go Design Log Worker

## Task Overview
The PaletteOps poster proofing and layout-preview pipeline processes large streams of Terraform `plan` and `apply` logs. During security auditing, workers failed to detect insecure infrastructure defaults, creating risks of exposed public proof galleries, unwatermarked high-resolution exports, aggressive CDN caching on transient preview endpoints, and unexpiring storage lifecycle configurations.

This task requires repairing and hardening the Go background worker (`paletteops-worker`) under `/app`.

## Key Components & Architecture
- **Worker Binary**: `/app/paletteops-worker` compiled from Go source in `/app`.
- **Corpus Datasets**: `/app/corpus/terraform_plan_logs.json`, `/app/corpus/terraform_apply_logs.json`.
- **Golden Snapshots**: `/app/golden/expected_remediation_snapshots.txt`.
- **Policy Engine**: Validates `PUBLIC_GALLERY_EXPOSURE`, `UNWATERMARKED_EXPORT`, `BROAD_CDN_CACHE`, and `MISSING_RETENTION_LIMIT`.
- **Verification**: PyTest suite in `/tests/test_outputs.py` executed by `/tests/test.sh`.

## Verification & Oracle Solution
- **Verifier**: Standalone Python 3.13 container running PyTest.
- **Oracle Solution**: `solution/solve.sh` updates Go source files under `/app`, compiles `/app/paletteops-worker`, and passes all test assertions.
