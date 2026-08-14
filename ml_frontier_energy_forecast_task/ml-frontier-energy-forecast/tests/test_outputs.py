import csv
import json
from pathlib import Path

METRICS_PATH = Path("/app/output/metrics.json")
PREDICTIONS_PATH = Path("/app/output/predictions.csv")

EXPECTED_METRICS = {
    "rmse": 19.8554,
    "mae": 13.8297,
    "r2": 0.8962,
    "total_train": 233,
    "total_test": 59,
    "total_rows": 292,
    "duplicates_removed": 19,
    "dropped_target": 9,
    "imputed_temp": 21,
    "imputed_humidity": 15,
}


def test_metrics_json_exists():
    """Verify that the metrics.json file exists."""
    assert METRICS_PATH.exists(), "metrics.json does not exist"


def test_predictions_csv_exists():
    """Verify that the predictions.csv file exists."""
    assert PREDICTIONS_PATH.exists(), "predictions.csv does not exist"


def test_metrics_is_valid_json():
    """Verify that metrics.json contains valid JSON."""
    with open(METRICS_PATH, encoding="utf-8") as f:
        data = json.load(f)
    assert isinstance(data, dict), "metrics.json must be a JSON object"


def test_expected_keys():
    """Verify that metrics.json contains all required keys."""
    with open(METRICS_PATH, encoding="utf-8") as f:
        data = json.load(f)
    expected_keys = sorted(EXPECTED_METRICS.keys())
    actual_keys = sorted(data.keys())
    assert actual_keys == expected_keys, (
        f"Keys mismatch: got {actual_keys}, expected {expected_keys}"
    )


def test_rmse():
    """Verify that RMSE metric matches expected value."""
    with open(METRICS_PATH, encoding="utf-8") as f:
        data = json.load(f)
    assert data["rmse"] == EXPECTED_METRICS["rmse"], (
        f"rmse mismatch: got {data['rmse']}, expected {EXPECTED_METRICS['rmse']}"
    )


def test_mae():
    """Verify that MAE metric matches expected value."""
    with open(METRICS_PATH, encoding="utf-8") as f:
        data = json.load(f)
    assert data["mae"] == EXPECTED_METRICS["mae"], (
        "mae mismatch"
    )


def test_r2():
    """Verify that R-squared metric matches expected value."""
    with open(METRICS_PATH, encoding="utf-8") as f:
        data = json.load(f)
    assert data["r2"] == EXPECTED_METRICS["r2"], (
        "r2 mismatch"
    )


def test_total_train():
    """Verify that training row count matches expected value."""
    with open(METRICS_PATH, encoding="utf-8") as f:
        data = json.load(f)
    assert data["total_train"] == EXPECTED_METRICS["total_train"], (
        "total_train mismatch"
    )


def test_total_test():
    """Verify that test row count matches expected value."""
    with open(METRICS_PATH, encoding="utf-8") as f:
        data = json.load(f)
    assert data["total_test"] == EXPECTED_METRICS["total_test"], (
        "total_test mismatch"
    )


def test_total_rows():
    """Verify that total rows count matches expected value."""
    with open(METRICS_PATH, encoding="utf-8") as f:
        data = json.load(f)
    assert data["total_rows"] == EXPECTED_METRICS["total_rows"], (
        "total_rows mismatch"
    )


def test_duplicates_removed():
    """Verify that duplicates removed count matches expected value."""
    with open(METRICS_PATH, encoding="utf-8") as f:
        data = json.load(f)
    assert data["duplicates_removed"] == EXPECTED_METRICS["duplicates_removed"], (
        "duplicates_removed mismatch"
    )


def test_dropped_target():
    """Verify that dropped target rows count matches expected value."""
    with open(METRICS_PATH, encoding="utf-8") as f:
        data = json.load(f)
    assert data["dropped_target"] == EXPECTED_METRICS["dropped_target"], (
        "dropped_target mismatch"
    )


def test_imputed_temp():
    """Verify that imputed temperature count matches expected value."""
    with open(METRICS_PATH, encoding="utf-8") as f:
        data = json.load(f)
    assert data["imputed_temp"] == EXPECTED_METRICS["imputed_temp"], (
        "imputed_temp mismatch"
    )


def test_imputed_humidity():
    """Verify that imputed humidity count matches expected value."""
    with open(METRICS_PATH, encoding="utf-8") as f:
        data = json.load(f)
    assert data["imputed_humidity"] == EXPECTED_METRICS["imputed_humidity"], (
        "imputed_humidity mismatch"
    )


def test_metrics_trailing_newline():
    """Verify that metrics.json ends with a trailing newline."""
    content = METRICS_PATH.read_bytes()
    assert content.endswith(b"\n"), "metrics.json must end with trailing newline"


def test_predictions_header():
    """Verify that predictions.csv has the correct header row."""
    with open(PREDICTIONS_PATH, encoding="utf-8") as f:
        reader = csv.reader(f)
        header = next(reader)
    assert header == ["epoch", "building_id", "predicted_consumption"], (
        f"Unexpected header: {header}"
    )


def test_predictions_trailing_newline():
    """Verify that predictions.csv ends with a trailing newline."""
    content = PREDICTIONS_PATH.read_bytes()
    assert content.endswith(b"\n"), "predictions.csv must end with trailing newline"


def test_predictions_row_count():
    """Verify that predictions.csv has the correct number of test rows."""
    with open(PREDICTIONS_PATH, encoding="utf-8") as f:
        reader = csv.reader(f)
        row_count = sum(1 for _ in reader) - 1
    assert row_count == EXPECTED_METRICS["total_test"], (
        f"predictions.csv has {row_count} data rows, expected {EXPECTED_METRICS['total_test']}"
    )


def test_predictions_sorted():
    """Verify that predictions.csv rows are sorted by epoch then building_id."""
    with open(PREDICTIONS_PATH, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        keys = [(int(row["epoch"]), row["building_id"]) for row in reader]
    assert keys == sorted(keys), "predictions.csv must be sorted by epoch, building_id"


def test_predictions_consumption_format():
    """Verify that predicted consumption has exactly 2 decimal places."""
    with open(PREDICTIONS_PATH, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            value = row["predicted_consumption"]
            parts = value.split(".")
            assert len(parts) == 2 and len(parts[1]) == 2, (
                f"predicted_consumption '{value}' does not have exactly 2 decimal places"
            )


def test_no_leaked_dirs():
    """Verify that solution, tests, and environment directories are not present."""
    assert not Path("/app/solution").exists(), "solution/ leaked into image"
    assert not Path("/app/tests").exists(), "tests/ leaked into image"
    assert not Path("/app/environment").exists(), "environment/ leaked into image"
