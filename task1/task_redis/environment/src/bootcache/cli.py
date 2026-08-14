import argparse
import json
import os
import sys
from bootcache.aof_parser import AOFParser
from bootcache.sql_loader import SQLLoader
from bootcache.reconciler import CacheReconciler


def main():
    parser = argparse.ArgumentParser(description="Redis Frontend Boot Cache Recovery CLI")
    parser.add_argument("--aof", required=True, help="Path to damaged AOF file")
    parser.add_argument("--db", required=True, help="Path to surviving SQLite database")
    parser.add_argument("--output", required=True, help="Output JSON cache manifest path")

    args = parser.parse_args()

    aof_parser = AOFParser(args.aof)
    aof_data = aof_parser.parse()

    sql_loader = SQLLoader(args.db)
    sql_nav = sql_loader.load_category_tree()
    sql_flags = sql_loader.load_feature_flags_and_variants()

    reconciler = CacheReconciler(aof_data, sql_nav, sql_flags)
    reconciled_keys = reconciler.reconcile()

    manifest_payload = {
        "version": "2.0.0",
        "metadata": {
            "environment": "production",
            "reference_epoch": 1770000000000
        },
        "total_keys": len(reconciled_keys),
        "keys": dict(sorted(reconciled_keys.items()))
    }

    checksum = reconciler.compute_manifest_checksum(manifest_payload)
    manifest_payload["manifest_checksum"] = checksum

    out_dir = os.path.dirname(os.path.abspath(args.output))
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)

    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(manifest_payload, f, indent=2)

    print(f"Generated cache manifest at {args.output} (checksum: {checksum})")


if __name__ == "__main__":
    main()
