# Harden Gatehouse CA Fastify Admission & SQLite Verifier Engine

## Task Summary
During a production release rollout, the Gatehouse CA release admission system accepted a forged OCI container spec containing malicious layer payloads. Investigation revealed that the background admission worker (`/app/src/verifier.js`) and Fastify REST API (`/app/src/server.js`):
1. **GPG Signer Revocation Bypass**: Accepted tags signed by revoked key fingerprints.
2. **Layer Digest Discrepancy**: Verified top-level manifest digests while ignoring tampered OCI image layer digests (`layer_digests`).
3. **Hook Compliance Failure**: Skipped verifying mandatory repository hooks (`pre-receive`, `security-audit`, and `post-commit`).
4. **Audit Trail Omission**: Failed to persist audit records into the SQLite database (`/app/db/admission.db`) table `admission_audit_logs`.
5. **Graphviz Decision Graph Omission**: Failed to produce deterministic Graphviz `dot -Tplain` decision graphs.

## Architecture
- **Fastify Admission API**: `src/server.js` listening on port 3000.
- **Verification Engine**: `src/verifier.js`.
- **Database**: SQLite `db/admission.db` initialized via `db/schema.sql`.
- **GPG Registries**: `config/trusted_signers.json`, `config/trusted_tags.json`.
- **Corpus**: `corpus/oci-trust-incident-corpus.json`.
- **Git Hooks**: `hooks/pre-receive`, `hooks/security-audit`, `hooks/post-commit`.

## Verification & Solution
- **Verifier**: PyTest suite in `tests/test_outputs.py` executed by `tests/test.sh`.
- **Oracle Solution**: `solution/solve.sh` patches `src/verifier.js` and initializes permissions/schema.
