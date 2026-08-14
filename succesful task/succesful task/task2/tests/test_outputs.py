import json
import csv
from pathlib import Path

METRICS_PATH = Path("/app/output/metrics.json")
PREDICTIONS_PATH = Path("/app/output/predictions.csv")

EXPECTED_METRICS = {
    "accuracy": 0.475,
    "precision_weighted": 0.466,
    "recall_weighted": 0.475,
    "f1_weighted": 0.4679,
    "total_train": 160,
    "total_test": 40,
    "true_positives": 6,
    "true_negatives": 13,
    "false_positives": 9,
    "false_negatives": 12,
}


def test_metrics_json_exists():
    """Verify that the metrics.json file exists at /app/output/metrics.json."""
    assert METRICS_PATH.exists(), f"File {METRICS_PATH} does not exist"


def test_predictions_csv_exists():
    """Verify that the predictions.csv file exists at /app/output/predictions.csv."""
    assert PREDICTIONS_PATH.exists(), f"File {PREDICTIONS_PATH} does not exist"


def test_metrics_is_valid_json():
    """Verify that metrics.json contains valid JSON."""
    with open(METRICS_PATH, encoding="utf-8") as f:
        data = json.load(f)
    assert isinstance(data, dict), "metrics.json must be a JSON object"


def test_metrics_keys():
    """Verify that metrics.json contains all required keys."""
    with open(METRICS_PATH, encoding="utf-8") as f:
        data = json.load(f)
    expected_keys = sorted(EXPECTED_METRICS.keys())
    actual_keys = sorted(data.keys())
    assert actual_keys == expected_keys, (
        f"Keys mismatch: got {actual_keys}, expected {expected_keys}"
    )


def test_accuracy():
    """Verify that accuracy metric equals 0.475."""
    with open(METRICS_PATH, encoding="utf-8") as f:
        data = json.load(f)
    assert data["accuracy"] == EXPECTED_METRICS["accuracy"], (
        f"accuracy mismatch: got {data['accuracy']}, expected {EXPECTED_METRICS['accuracy']}"
    )


def test_precision_weighted():
    """Verify that precision_weighted metric equals 0.466."""
    with open(METRICS_PATH, encoding="utf-8") as f:
        data = json.load(f)
    assert data["precision_weighted"] == EXPECTED_METRICS["precision_weighted"], (
        f"precision_weighted mismatch: got {data['precision_weighted']}, expected {EXPECTED_METRICS['precision_weighted']}"
    )


def test_recall_weighted():
    """Verify that recall_weighted metric equals 0.475."""
    with open(METRICS_PATH, encoding="utf-8") as f:
        data = json.load(f)
    assert data["recall_weighted"] == EXPECTED_METRICS["recall_weighted"], (
        f"recall_weighted mismatch: got {data['recall_weighted']}, expected {EXPECTED_METRICS['recall_weighted']}"
    )


def test_f1_weighted():
    """Verify that f1_weighted metric equals 0.4679."""
    with open(METRICS_PATH, encoding="utf-8") as f:
        data = json.load(f)
    assert data["f1_weighted"] == EXPECTED_METRICS["f1_weighted"], (
        f"f1_weighted mismatch: got {data['f1_weighted']}, expected {EXPECTED_METRICS['f1_weighted']}"
    )


def test_confusion_matrix_values():
    """Verify that confusion matrix values match expected counts."""
    with open(METRICS_PATH, encoding="utf-8") as f:
        data = json.load(f)
    assert data["true_positives"] == EXPECTED_METRICS["true_positives"], (
        f"true_positives mismatch"
    )
    assert data["true_negatives"] == EXPECTED_METRICS["true_negatives"], (
        f"true_negatives mismatch"
    )
    assert data["false_positives"] == EXPECTED_METRICS["false_positives"], (
        f"false_positives mismatch"
    )
    assert data["false_negatives"] == EXPECTED_METRICS["false_negatives"], (
        f"false_negatives mismatch"
    )


def test_train_test_split():
    """Verify that train/test split counts match expected values."""
    with open(METRICS_PATH, encoding="utf-8") as f:
        data = json.load(f)
    assert data["total_train"] == EXPECTED_METRICS["total_train"], (
        f"total_train mismatch"
    )
    assert data["total_test"] == EXPECTED_METRICS["total_test"], (
        f"total_test mismatch"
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
    assert header == ["customer_id", "predicted_churn"], (
        f"Unexpected header: {header}"
    )


def test_predictions_trailing_newline():
    """Verify that predictions.csv ends with a trailing newline."""
    content = PREDICTIONS_PATH.read_bytes()
    assert content.endswith(b"\n"), "predictions.csv must end with trailing newline"


def test_predictions_row_count():
    """Verify that predictions.csv has the correct number of test samples."""
    with open(PREDICTIONS_PATH, encoding="utf-8") as f:
        reader = csv.reader(f)
        row_count = sum(1 for _ in reader) - 1
    assert row_count == EXPECTED_METRICS["total_test"], (
        f"predictions.csv has {row_count} data rows, expected {EXPECTED_METRICS['total_test']}"
    )


def test_no_leaked_dirs():
    """Verify that solution, tests, and environment directories are not present in the output."""
    assert not Path("/app/solution").exists(), "solution/ leaked into image"
    assert not Path("/app/tests").exists(), "tests/ leaked into image"
    assert not Path("/app/environment").exists(), "environment/ leaked into image"
