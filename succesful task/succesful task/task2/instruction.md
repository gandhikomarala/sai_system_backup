Preprocess a messy customer churn dataset, train a LogisticRegression classifier, and compute evaluation metrics.

The dataset is at `/app/data/dataset.csv` with columns: `customer_id`, `age`, `tenure`, `score`, `monthly_charges`, `total_charges`, `churn`.

Complete these steps in order:

1. Load CSV and strip whitespace from all string columns
2. Remove exact duplicate rows (keep first occurrence) on raw stripped data
3. Clean `score` column: remove commas, clip to [0, 100], fill NaN with median
4. Encode `churn` column: yes/y/true/1 → 1, no/n/false/0 → 0, empty/other → 0
5. Split data: first 80% rows train, remaining test (deterministic, no random)
6. Train `LogisticRegression(max_iter=1000, random_state=42)` on features: age, tenure, score, monthly_charges, total_charges
7. Predict on test set and compute metrics using `sklearn.metrics`
8. Write outputs to `/app/output/`

## Outputs

**`/app/output/metrics.json`**: JSON with keys accuracy, precision_weighted, recall_weighted, f1_weighted (rounded to 4 decimal places), total_train, total_test, true_positives, true_negatives, false_positives, false_negatives. Must end with trailing newline.

**`/app/output/predictions.csv`**: Header `customer_id,predicted_churn`, one row per test sample sorted by customer_id. Must end with trailing newline.
