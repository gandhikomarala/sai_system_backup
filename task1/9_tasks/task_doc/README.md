# Recover a Polars-backed Log Storage Engine

This task repairs the `eventstore` Python package to recover an append-only WAL storage engine after an unclean crash in `/app/fixtures/store_crash_fixture`.

## Core Features
1. **Binary WAL CRC32 Integrity Checking**:
   - Parses binary records (`[len:4][crc32:4][tx_id:4][type:1][payload]`).
   - Rejects corrupted or torn writes where CRC32 checksums fail.

2. **Transaction Rollback & WAL Truncation**:
   - Only committed transactions (`TX_COMMIT`) are indexed.
   - Uncommitted/aborted transactions and trailing torn bytes are truncated at the valid commit boundary.

3. **Polars Parquet Secondary Index**:
   - Rebuilds `index.parquet` using Polars (`pl.DataFrame`) with schema `(key, tx_id, val, offset)`.

## Verification
Run tests using Pytest:
```bash
python3 -m pytest tests/test_outputs.py -v
```
