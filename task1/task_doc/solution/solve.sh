#!/bin/bash
set -euo pipefail

APP_DIR="${APP_DIR:-/app}"
if [ ! -d "$APP_DIR" ]; then
    APP_DIR="$(cd "$(dirname "$0")/../environment/app" 2>/dev/null || cd "$(dirname "$0")/../environment" && pwd)"
fi

mkdir -p "$APP_DIR/eventstore"

cat << 'EOF' > "$APP_DIR/eventstore/wal.py"
import os
import struct
import zlib
from collections import defaultdict

RECORD_BEGIN = 1
RECORD_DATA = 2
RECORD_COMMIT = 3
RECORD_ABORT = 4

class WALReader:
    def __init__(self, store_dir: str):
        self.store_dir = store_dir
        self.wal_path = os.path.join(store_dir, "wal_001.log")
        self.index_path = os.path.join(store_dir, "index.parquet")

    def recover(self):
        if not os.path.exists(self.wal_path):
            raise FileNotFoundError(f"WAL log file not found at {self.wal_path}")

        raw_size = os.path.getsize(self.wal_path)
        valid_records = []
        tx_records = defaultdict(list)
        committed_txs = set()
        last_commit_end_offset = 0

        with open(self.wal_path, "rb") as f:
            while True:
                record_start_offset = f.tell()
                header = f.read(8)
                if len(header) < 8:
                    break

                length, crc32 = struct.unpack(">II", header)
                if length < 5 or record_start_offset + 8 + length > raw_size:
                    break

                body = f.read(length)
                if len(body) < length:
                    break

                computed_crc = zlib.crc32(body) & 0xFFFFFFFF
                if crc32 != computed_crc:
                    break

                tx_id, rec_type = struct.unpack(">IB", body[:5])
                payload = body[5:]

                rec_info = {
                    "offset": record_start_offset,
                    "tx_id": tx_id,
                    "rec_type": rec_type,
                    "payload": payload
                }
                valid_records.append(rec_info)
                tx_records[tx_id].append(rec_info)

                if rec_type == RECORD_COMMIT:
                    committed_txs.add(tx_id)
                    last_commit_end_offset = f.tell()

        # Truncate WAL to last committed record end offset
        with open(self.wal_path, "r+b") as f:
            f.truncate(last_commit_end_offset)

        # Collect committed DATA records
        committed_data = []
        for rec in valid_records:
            if rec["tx_id"] in committed_txs and rec["rec_type"] == RECORD_DATA:
                payload = rec["payload"]
                if len(payload) >= 2:
                    key_len = struct.unpack(">H", payload[:2])[0]
                    if len(payload) >= 2 + key_len:
                        key = payload[2:2 + key_len].decode("utf-8", errors="replace")
                        val = payload[2 + key_len:].decode("utf-8", errors="replace")
                        committed_data.append({
                            "key": key,
                            "tx_id": rec["tx_id"],
                            "val": val,
                            "offset": rec["offset"]
                        })

        from eventstore.index import IndexManager
        idx_mgr = IndexManager(self.index_path)
        idx_mgr.rebuild(committed_data)
EOF

cat << 'EOF' > "$APP_DIR/eventstore/index.py"
import os
import polars as pl

class IndexManager:
    def __init__(self, index_path: str):
        self.index_path = index_path

    def rebuild(self, records):
        if not records:
            df = pl.DataFrame(schema={
                "key": pl.Utf8,
                "tx_id": pl.UInt32,
                "val": pl.Utf8,
                "offset": pl.UInt64
            })
        else:
            keys = [r["key"] for r in records]
            tx_ids = [r["tx_id"] for r in records]
            vals = [r["val"] for r in records]
            offsets = [r["offset"] for r in records]

            df = pl.DataFrame({
                "key": pl.Series(keys, dtype=pl.Utf8),
                "tx_id": pl.Series(tx_ids, dtype=pl.UInt32),
                "val": pl.Series(vals, dtype=pl.Utf8),
                "offset": pl.Series(offsets, dtype=pl.UInt64)
            }).sort(["key", "offset"])

        os.makedirs(os.path.dirname(os.path.abspath(self.index_path)), exist_ok=True)
        df.write_parquet(self.index_path)
EOF

cat << 'EOF' > "$APP_DIR/eventstore/cli.py"
import argparse
import sys
from eventstore.wal import WALReader

def main():
    parser = argparse.ArgumentParser(description="EventStore CLI Utility")
    subparsers = parser.add_subparsers(dest="command")

    repair_parser = subparsers.add_parser("repair", help="Repair crashed EventStore directory")
    repair_parser.add_argument("store_dir", help="Path to store directory containing WAL and index")

    args = parser.parse_args()

    if args.command == "repair":
        reader = WALReader(args.store_dir)
        reader.recover()
    else:
        parser.print_help()
        sys.exit(1)

if __name__ == "__main__":
    main()
EOF

echo "Solution applied successfully to $APP_DIR/eventstore"
