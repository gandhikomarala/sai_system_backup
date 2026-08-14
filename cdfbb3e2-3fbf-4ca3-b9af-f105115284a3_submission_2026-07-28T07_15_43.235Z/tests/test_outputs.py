import csv
import json
from pathlib import Path

METRICS_PATH = Path("/app/output/metrics.json")
PREDICTIONS_PATH = Path("/app/output/predictions.csv")

EXPECTED_METRICS = {
    "accuracy": 0.875,
    "precision_macro": 0.877,
    "recall_macro": 0.876,
    "f1_macro": 0.8706,
    "precision_weighted": 0.8923,
    "recall_weighted": 0.875,
    "f1_weighted": 0.8782,
    "total_train": 160,
    "total_test": 40,
    "total_samples": 200,
    "confusion_matrix": [[14, 1, 0], [0, 10, 1], [0, 3, 11]],
}


def test_metrics_json_exists():
    assert METRICS_PATH.exists(), "metrics.json does not exist"


def test_predictions_csv_exists():
    assert PREDICTIONS_PATH.exists(), "predictions.csv does not exist"


def test_metrics_is_valid_json():
    with open(METRICS_PATH, encoding="utf-8") as f:
        data = json.load(f)
    assert isinstance(data, dict), "metrics.json must be a JSON object"


def test_expected_keys():
    with open(METRICS_PATH, encoding="utf-8") as f:
        data = json.load(f)
    expected_keys = sorted(EXPECTED_METRICS.keys())
    actual_keys = sorted(data.keys())
    assert actual_keys == expected_keys, (
        f"Keys mismatch: got {actual_keys}, expected {expected_keys}"
    )


def test_accuracy():
    with open(METRICS_PATH, encoding="utf-8") as f:
        data = json.load(f)
    assert data["accuracy"] == EXPECTED_METRICS["accuracy"], (
        f"accuracy mismatch: got {data['accuracy']}, expected {EXPECTED_METRICS['accuracy']}"
    )


def test_precision_macro():
    with open(METRICS_PATH, encoding="utf-8") as f:
        data = json.load(f)
    assert data["precision_macro"] == EXPECTED_METRICS["precision_macro"], (
        f"precision_macro mismatch: got {data['precision_macro']}"
    )


def test_recall_macro():
    with open(METRICS_PATH, encoding="utf-8") as f:
        data = json.load(f)
    assert data["recall_macro"] == EXPECTED_METRICS["recall_macro"], (
        f"recall_macro mismatch: got {data['recall_macro']}"
    )


def test_f1_macro():
    with open(METRICS_PATH, encoding="utf-8") as f:
        data = json.load(f)
    assert data["f1_macro"] == EXPECTED_METRICS["f1_macro"], (
        "f1_macro mismatch"
    )


def test_precision_weighted():
    with open(METRICS_PATH, encoding="utf-8") as f:
        data = json.load(f)
    assert data["precision_weighted"] == EXPECTED_METRICS["precision_weighted"], (
        "precision_weighted mismatch"
    )


def test_recall_weighted():
    with open(METRICS_PATH, encoding="utf-8") as f:
        data = json.load(f)
    assert data["recall_weighted"] == EXPECTED_METRICS["recall_weighted"], (
        "recall_weighted mismatch"
    )


def test_f1_weighted():
    with open(METRICS_PATH, encoding="utf-8") as f:
        data = json.load(f)
    assert data["f1_weighted"] == EXPECTED_METRICS["f1_weighted"], (
        "f1_weighted mismatch"
    )


def test_confusion_matrix():
    with open(METRICS_PATH, encoding="utf-8") as f:
        data = json.load(f)
    assert data["confusion_matrix"] == EXPECTED_METRICS["confusion_matrix"], (
        f"confusion_matrix mismatch: got {data['confusion_matrix']}, expected {EXPECTED_METRICS['confusion_matrix']}"
    )


def test_train_test_counts():
    with open(METRICS_PATH, encoding="utf-8") as f:
        data = json.load(f)
    assert data["total_train"] == EXPECTED_METRICS["total_train"], (
        "total_train mismatch"
    )
    assert data["total_test"] == EXPECTED_METRICS["total_test"], (
        "total_test mismatch"
    )


def test_total_samples():
    with open(METRICS_PATH, encoding="utf-8") as f:
        data = json.load(f)
    assert data["total_samples"] == EXPECTED_METRICS["total_samples"], (
        "total_samples mismatch"
    )


def test_metrics_trailing_newline():
    content = METRICS_PATH.read_bytes()
    assert content.endswith(b"\n"), "metrics.json must end with trailing newline"


def test_predictions_header():
    with open(PREDICTIONS_PATH, encoding="utf-8") as f:
        reader = csv.reader(f)
        header = next(reader)
    assert header == ["sender", "predicted_category"], (
        f"Unexpected header: {header}"
    )


def test_predictions_trailing_newline():
    content = PREDICTIONS_PATH.read_bytes()
    assert content.endswith(b"\n"), "predictions.csv must end with trailing newline"


def test_predictions_row_count():
    with open(PREDICTIONS_PATH, encoding="utf-8") as f:
        reader = csv.reader(f)
        row_count = sum(1 for _ in reader) - 1
    assert row_count == EXPECTED_METRICS["total_test"], (
        f"predictions.csv has {row_count} data rows, expected {EXPECTED_METRICS['total_test']}"
    )


def test_no_leaked_dirs():
    assert not Path("/app/solution").exists(), "solution/ leaked into image"
    assert not Path("/app/tests").exists(), "tests/ leaked into image"
    assert not Path("/app/environment").exists(), "environment/ leaked into image"
