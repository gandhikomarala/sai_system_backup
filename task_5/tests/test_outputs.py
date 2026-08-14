import json
import csv
from pathlib import Path

METRICS = Path("/app/output/metrics.json")
PREDS = Path("/app/output/predictions.csv")

EXPECTED = {
    "accuracy": 0.75,
    "precision_macro": 0.75,
    "recall_macro": 0.75,
    "f1_macro": 0.75,
    "confusion_matrix": [[3, 0, 0], [0, 4, 0], [0, 1, 2]]
}

def test_metrics_exists():
    assert METRICS.exists()

def test_predictions_exists():
    assert PREDS.exists()

def test_metrics_content():
    with open(METRICS) as f:
        data = json.load(f)
    for key, val in EXPECTED.items():
        if key == "confusion_matrix":
            assert data[key] == val
        else:
            assert abs(data[key] - val) < 0.001

def test_predictions_format():
    with open(PREDS) as f:
        reader = csv.reader(f)
        header = next(reader)
        assert header == ["sender", "predicted_category"]
        count = sum(1 for _ in reader)
        assert count == 4   # 20 rows * 0.2 = 4 test samples