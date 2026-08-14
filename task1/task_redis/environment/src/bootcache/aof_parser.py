import re
from typing import Dict, Any, List, Optional


class AOFParser:
    """RESP Protocol parser for Redis AOF streams.

    Flawed implementation stub:
    Fails on HMSET, ZADD, PEXPIREAT, and corrupted frame boundary resynchronization.
    """

    def __init__(self, aof_path: str):
        self.aof_path = aof_path

    def parse(self) -> Dict[str, Any]:
        extracted_data: Dict[str, Any] = {}

        try:
            with open(self.aof_path, "r", encoding="utf-8", errors="ignore") as f:
                lines = [line.rstrip("\r\n") for line in f.readlines()]
        except FileNotFoundError:
            return extracted_data

        i = 0
        n = len(lines)

        while i < n:
            line = lines[i]
            if line.startswith("*"):
                try:
                    count = int(line[1:])
                    # Naive stub: only handles SET and simple HSET
                    if i + 2 < n and lines[i + 2].upper() == "SET":
                        key = lines[i + 4] if i + 4 < n else ""
                        val = lines[i + 6] if i + 6 < n else ""
                        extracted_data[key] = val
                except (ValueError, IndexError):
                    pass
            i += 1

        return extracted_data
