import csv
import json
from pathlib import Path

KEY_PATH = Path("/app/key.txt")
PREDICTIONS_PATH = Path("/app/output/predictions.csv")
METRICS_PATH = Path("/app/output/metrics.json")


def test_key_file_exists():
    """Verify that the key.txt file exists at /app/key.txt."""
    assert KEY_PATH.exists(), f"File {KEY_PATH} does not exist"


def test_key_value():
    """Verify that the key value is the correct sum of all weight values."""
    content = KEY_PATH.read_text().strip()
    assert content == "162177", f"Expected key to be 162177, got '{content}'"


def test_predictions_csv_exists():
    """Verify that the predictions.csv file exists."""
    assert PREDICTIONS_PATH.exists(), f"File {PREDICTIONS_PATH} does not exist"


def test_predictions_csv_header():
    """Verify that predictions.csv has the correct header row."""
    with open(PREDICTIONS_PATH, encoding="utf-8") as f:
        reader = csv.reader(f)
        header = next(reader)
    assert header == ["id", "score", "predicted_label", "true_label"], (
        f"Expected header ['id', 'score', 'predicted_label', 'true_label'] "
        f"but got {header}"
    )


def test_predictions_row_count():
    """Verify that predictions.csv has exactly 31 data rows."""
    with open(PREDICTIONS_PATH, encoding="utf-8") as f:
        rows = list(csv.reader(f))
    data_rows = len(rows) - 1
    assert data_rows == 31, f"Expected 31 data rows but got {data_rows}"


def test_txn_001_predicted_correctly():
    """Verify that TXN-001 is predicted as refund with score 130.00."""
    rows = _read_csv(PREDICTIONS_PATH)
    txn001 = [r for r in rows if r[0] == "TXN-001"]
    assert len(txn001) == 1, f"Expected exactly 1 TXN-001 row, found {len(txn001)}"
    assert txn001[0][1] == "130.00", f"Expected score 130.00, got '{txn001[0][1]}'"
    assert txn001[0][2] == "refund", f"Expected predicted refund, got '{txn001[0][2]}'"


def test_txn_003_predicted_correctly():
    """Verify that TXN-003 is predicted as purchase with score 210.00."""
    rows = _read_csv(PREDICTIONS_PATH)
    txn003 = [r for r in rows if r[0] == "TXN-003"]
    assert len(txn003) == 1, f"Expected exactly 1 TXN-003 row, found {len(txn003)}"
    assert txn003[0][1] == "210.00", f"Expected score 210.00, got '{txn003[0][1]}'"
    assert txn003[0][2] == "purchase", f"Expected predicted purchase, got '{txn003[0][2]}'"


def test_txn_008_predicted_correctly():
    """Verify that TXN-008 is predicted as refund with score 75.00."""
    rows = _read_csv(PREDICTIONS_PATH)
    txn008 = [r for r in rows if r[0] == "TXN-008"]
    assert len(txn008) == 1, f"Expected exactly 1 TXN-008 row, found {len(txn008)}"
    assert txn008[0][1] == "75.00", f"Expected score 75.00, got '{txn008[0][1]}'"
    assert txn008[0][2] == "refund", f"Expected predicted refund, got '{txn008[0][2]}'"


def test_txn_013_is_false_positive():
    """Verify that TXN-013 is a false positive (predicted purchase, actual refund)."""
    rows = _read_csv(PREDICTIONS_PATH)
    txn013 = [r for r in rows if r[0] == "TXN-013"]
    assert len(txn013) == 1, f"Expected exactly 1 TXN-013 row, found {len(txn013)}"
    assert txn013[0][1] == "999.99", f"Expected score 999.99, got '{txn013[0][1]}'"
    assert txn013[0][2] == "purchase", f"Expected predicted purchase, got '{txn013[0][2]}'"
    assert txn013[0][3] == "refund", f"Expected true label refund, got '{txn013[0][3]}'"


def test_txn_028_predicted_correctly():
    """Verify that TXN-028 is predicted as purchase with score 2000.00."""
    rows = _read_csv(PREDICTIONS_PATH)
    txn028 = [r for r in rows if r[0] == "TXN-028"]
    assert len(txn028) == 1, f"Expected exactly 1 TXN-028 row, found {len(txn028)}"
    assert txn028[0][1] == "2000.00", f"Expected score 2000.00, got '{txn028[0][1]}'"
    assert txn028[0][2] == "purchase", f"Expected predicted purchase, got '{txn028[0][2]}'"


def test_scores_two_decimal_places():
    """Verify that all scores in predictions.csv have exactly 2 decimal places."""
    rows = _read_csv(PREDICTIONS_PATH)
    for row in rows:
        score = row[1]
        assert "." in score, f"Score '{score}' missing decimal point"
        decimal_places = len(score.split(".")[1])
        assert decimal_places == 2, (
            f"Score '{score}' has {decimal_places} decimal places, expected 2"
        )


def test_labels_are_valid():
    """Verify that all predicted and true labels are either purchase or refund."""
    rows = _read_csv(PREDICTIONS_PATH)
    for row in rows:
        assert row[2] in ("purchase", "refund"), (
            f"Invalid predicted_label '{row[2]}'"
        )
        assert row[3] in ("purchase", "refund"), (
            f"Invalid true_label '{row[3]}'"
        )


def test_csv_trailing_newline():
    """Verify that predictions.csv ends with a trailing newline."""
    content = PREDICTIONS_PATH.read_bytes()
    assert content.endswith(b"\n"), "predictions.csv does not end with trailing newline"


def test_metrics_json_exists():
    """Verify that the metrics.json file exists."""
    assert METRICS_PATH.exists(), f"File {METRICS_PATH} does not exist"


def test_json_trailing_newline():
    """Verify that metrics.json ends with a trailing newline."""
    content = METRICS_PATH.read_bytes()
    assert content.endswith(b"\n"), "metrics.json does not end with trailing newline"


def test_metrics_accuracy():
    """Verify that accuracy metric is 0.74."""
    metrics = _load_json()
    assert metrics["accuracy"] == 0.74, (
        f"Expected accuracy=0.74, got {metrics['accuracy']}"
    )


def test_metrics_precision():
    """Verify that precision metric is 0.94."""
    metrics = _load_json()
    assert metrics["precision"] == 0.94, (
        f"Expected precision=0.94, got {metrics['precision']}"
    )


def test_metrics_recall():
    """Verify that recall metric is 0.71."""
    metrics = _load_json()
    assert metrics["recall"] == 0.71, (
        f"Expected recall=0.71, got {metrics['recall']}"
    )


def test_metrics_f1():
    """Verify that F1 score metric is 0.81."""
    metrics = _load_json()
    assert metrics["f1"] == 0.81, (
        f"Expected f1=0.81, got {metrics['f1']}"
    )


def test_metrics_threshold():
    """Verify that the threshold value is 162.18."""
    metrics = _load_json()
    assert metrics["threshold"] == 162.18, (
        f"Expected threshold=162.18, got {metrics['threshold']}"
    )


def test_metrics_total_records():
    """Verify that total_records count is 31."""
    metrics = _load_json()
    assert metrics["total_records"] == 31, (
        f"Expected total_records=31, got {metrics['total_records']}"
    )


def test_metrics_accuracy_exact_precision():
    """Verify that accuracy is formatted as exactly 0.74 in raw JSON."""
    raw = METRICS_PATH.read_text(encoding="utf-8")
    assert '"accuracy": 0.74' in raw, (
        "accuracy must be formatted as exactly '0.74' in raw JSON"
    )


def test_metrics_precision_exact_precision():
    """Verify that precision is formatted as exactly 0.94 in raw JSON."""
    raw = METRICS_PATH.read_text(encoding="utf-8")
    assert '"precision": 0.94' in raw, (
        "precision must be formatted as exactly '0.94' in raw JSON"
    )


def test_metrics_threshold_exact_precision():
    """Verify that threshold is formatted as exactly 162.18 in raw JSON."""
    raw = METRICS_PATH.read_text(encoding="utf-8")
    assert '"threshold": 162.18' in raw, (
        "threshold must be formatted as exactly '162.18' in raw JSON"
    )


def test_no_leaked_dirs():
    """Verify that solution, tests, and environment directories are not present in the output."""
    assert not Path("/app/solution").exists(), "solution/ leaked into image"
    assert not Path("/app/tests").exists(), "tests/ leaked into image"
    assert not Path("/app/environment").exists(), "environment/ leaked into image"


def _read_csv(path):
    with open(path, encoding="utf-8") as f:
        reader = csv.reader(f)
        next(reader)
        return list(reader)


def _load_json():
    with open(METRICS_PATH, encoding="utf-8") as f:
        return json.load(f)
