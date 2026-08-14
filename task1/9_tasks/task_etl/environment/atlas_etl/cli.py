"""CLI entrypoint for AtlasCDN Log ETL."""

import sys
import argparse
from pathlib import Path
from atlas_etl.pipeline import process_cdn_logs

def main():
    parser = argparse.ArgumentParser(description="AtlasCDN Access Log ETL Runner")
    parser.add_argument("--log-dir", default="/app/data/logs", help="Path to log directory")
    parser.add_argument("--mapping-csv", default="/app/data/mappings/visitor_map.csv", help="Visitor mapping CSV")
    parser.add_argument("--db-path", default="/app/output/cdn_analytics.db", help="Output SQLite database path")
    parser.add_argument("--output-dir", default="/app/output/reports", help="Output reports directory")

    args = parser.parse_args()

    print(f"Starting AtlasCDN Log ETL...")
    process_cdn_logs(args.log_dir, args.mapping_csv, args.db_path, args.output_dir)
    print("ETL completed successfully.")

if __name__ == "__main__":
    main()
