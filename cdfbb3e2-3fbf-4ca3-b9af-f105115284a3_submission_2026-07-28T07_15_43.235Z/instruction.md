# ML Text Classification Evaluation

You are given a messy email dataset with three categories: spam, promo, and social. The data contains CSV formatting traps (quoted fields, embedded commas, newlines, and tabs). Your task is to build a text classification pipeline using TF-IDF and logistic regression, then compute exact evaluation metrics.

## Input Data

The dataset is at `/app/data/dataset.csv` with columns: `sender`, `subject`, `body`, `category`.

## Data Cleaning Requirements

Before any modeling, you must clean the data:

1. Strip leading and trailing whitespace from ALL string columns (sender, subject, body, category).
2. Remove exact duplicate rows (after stripping whitespace). Keep the FIRST occurrence only. Deduplication must happen before any other transformation.
3. For rows with missing or unrecognized category values (empty string or anything not in spam/promo/social), assign category 2 (social).

## Feature Engineering & Model Training

Build a scikit-learn Pipeline with two stages:
- Stage 1: `TfidfVectorizer` with ALL of these exact parameters:
  - `max_features=500`
  - `ngram_range=(1, 2)`
  - `stop_words='english'`
  - `min_df=2`
  - `max_df=0.95`
  - `sublinear_tf=True`
  - `lowercase=True`
  - `token_pattern=r'\b[a-zA-Z]{2,}\b'`
- Stage 2: `LogisticRegression` with these exact parameters:
  - `max_iter=2000`
  - `random_state=42`
  - `C=1.0`
  - `solver='lbfgs'`

Train the pipeline on the entire training set (first 80% of rows by index after dedup). Test on the remaining 20%. Use `int(total_rows * 0.8)` as the split index. Do NOT use random splitting.

## Metrics to Compute

After predicting on the test set, compute ALL of the following metrics using `sklearn.metrics`. Each float must be rounded to exactly 4 decimal places:

- `accuracy` — overall accuracy
- `precision_macro` — macro-averaged precision
- `recall_macro` — macro-averaged recall
- `f1_macro` — macro-averaged F1
- `precision_weighted` — weighted-averaged precision
- `recall_weighted` — weighted-averaged recall
- `f1_weighted` — weighted-averaged F1
- `true_positives` — diagonal sum of confusion matrix
- `false_positives` — off-diagonal column sums except correct predictions
- `false_negatives` — off-diagonal row sums except correct predictions
- `total_train` — integer count of training rows
- `total_test` — integer count of test rows
- `confusion_matrix` — 3x3 list-of-lists of integer counts

## Output Files

**File 1: `/app/output/metrics.json`**
A JSON object with all metrics above, pretty-printed with `indent=2`, ending with a trailing newline. Float values must be rounded to exactly 4 decimal places. The confusion matrix must be a 3x3 list-of-lists.

**File 2: `/app/output/predictions.csv`**
CSV with header `sender,predicted_category`. One row per test sample, sorted by sender ascending. Must end with a trailing newline.

## Critical Notes

- The category column is a 3-class string target (spam=0, promo=1, social=2)
- The TfidfVectorizer parameters listed above are mandatory — do not change or omit any
- The LogisticRegression parameters listed above are mandatory
- Deduplication must happen on RAW stripped text, NOT after feature extraction