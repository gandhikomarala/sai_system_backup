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
