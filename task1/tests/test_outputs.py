import json
import csv
from pathlib import Path

BIN_PATH = Path("/app/output/integrity.bin")
CSV_PATH = Path("/app/output/results.csv")
JSON_PATH = Path("/app/output/forensic.json")

EXPECTED_COMPOSITE_KEY = 16545
EXPECTED_TOTAL_TRIALS = 10
EXPECTED_HITS = 4
EXPECTED_MISSES = 6
EXPECTED_HIT_RATE = 0.4


def test_bin_exists():
    assert BIN_PATH.exists(), f"File {BIN_PATH} does not exist"


def test_csv_exists():
    assert CSV_PATH.exists(), f"File {CSV_PATH} does not exist"


def test_json_exists():
    assert JSON_PATH.exists(), f"File {JSON_PATH} does not exist"


def test_csv_header():
    with open(CSV_PATH, encoding="utf-8") as f:
        reader = csv.reader(f)
        header = next(reader)
    assert header == ["trial_id", "range", "verdict"], (
        f"Unexpected header: {header}"
    )


def test_csv_trailing_newline():
    content = CSV_PATH.read_bytes()
    assert content.endswith(b"\n"), "results.csv missing trailing newline"


def test_json_trailing_newline():
    content = JSON_PATH.read_bytes()
    assert content.endswith(b"\n"), "forensic.json missing trailing newline"


def test_json_fields():
    j = _load_json()
    assert isinstance(j["composite_key"], int), "composite_key must be integer"
    assert isinstance(j["total_trials"], int), "total_trials must be integer"
    assert isinstance(j["hits"], int), "hits must be integer"
    assert isinstance(j["misses"], int), "misses must be integer"
    assert isinstance(j["hit_rate"], float), "hit_rate must be float"


def test_no_leaked_dirs():
    assert not Path("/app/solution").exists(), "solution/ leaked into image"
    assert not Path("/app/tests").exists(), "tests/ leaked into image"
    assert not Path("/app/environment").exists(), "environment/ leaked into image"


def test_composite_key_value():
    key = int(BIN_PATH.read_text().strip())
    assert key == EXPECTED_COMPOSITE_KEY, (
        f"composite_key mismatch: got {key}, expected {EXPECTED_COMPOSITE_KEY}"
    )


def test_integrity_bin_no_trailing_newline():
    content = BIN_PATH.read_bytes()
    assert not content.endswith(b"\n"), (
        "integrity.bin must have NO trailing newline"
    )
    assert not content.endswith(b"\r\n"), (
        "integrity.bin must have NO trailing CRLF"
    )


def test_json_values():
    j = _load_json()
    assert j["composite_key"] == EXPECTED_COMPOSITE_KEY, (
        f"JSON composite_key: got {j['composite_key']}, expected {EXPECTED_COMPOSITE_KEY}"
    )
    assert j["total_trials"] == EXPECTED_TOTAL_TRIALS, (
        f"total_trials: got {j['total_trials']}, expected {EXPECTED_TOTAL_TRIALS}"
    )
    assert j["hits"] == EXPECTED_HITS, (
        f"hits: got {j['hits']}, expected {EXPECTED_HITS}"
    )
    assert j["misses"] == EXPECTED_MISSES, (
        f"misses: got {j['misses']}, expected {EXPECTED_MISSES}"
    )
    assert j["hit_rate"] == EXPECTED_HIT_RATE, (
        f"hit_rate: got {j['hit_rate']}, expected {EXPECTED_HIT_RATE}"
    )


def test_hit_rate_float_precision():
    j = _load_json()
    # hit_rate must have exactly 2 decimal places
    hr_str = f"{j['hit_rate']:.2f}"
    assert float(hr_str) == j["hit_rate"], (
        f"hit_rate {j['hit_rate']} does not have exactly 2 decimal places"
    )


def test_range_precision():
    with open(CSV_PATH, encoding="utf-8") as f:
        reader = csv.reader(f)
        next(reader)  # skip header
        for row in reader:
            trial_id, range_str, verdict = row
            # range must have exactly 6 decimal places
            parts = range_str.split(".")
            assert len(parts) == 2 and len(parts[1]) == 6, (
                f"trial {trial_id}: range '{range_str}' does not have exactly 6 decimal places"
            )
            # verify range parses as valid float
            float(range_str)


def test_csv_row_count():
    with open(CSV_PATH, encoding="utf-8") as f:
        reader = csv.reader(f)
        row_count = sum(1 for _ in reader) - 1  # subtract header
    assert row_count == EXPECTED_TOTAL_TRIALS, (
        f"CSV has {row_count} data rows, expected {EXPECTED_TOTAL_TRIALS}"
    )


def _load_json():
    with open(JSON_PATH, encoding="utf-8") as f:
        return json.load(f)
