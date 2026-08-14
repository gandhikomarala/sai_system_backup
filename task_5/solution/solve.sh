#!/bin/bash
set -e

pip install pytest
pytest /app/tests/test_output.py -v

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}ML Text Classification Pipeline${NC}"
echo -e "${GREEN}========================================${NC}"

# Ensure output directory exists
mkdir -p /app/output

# Check if Python is available
if ! command -v python3 &> /dev/null; then
    echo -e "${RED}Error: Python3 not found${NC}"
    exit 1
fi

echo -e "${YELLOW}Starting pipeline...${NC}"

# Run the Python script
python3 << 'PYEOF'
import csv
import json
import sys
import os
from collections import defaultdict
import warnings
warnings.filterwarnings('ignore')

# Try to import required libraries
try:
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import Pipeline
    from sklearn.metrics import (
        accuracy_score, 
        precision_score, 
        recall_score, 
        f1_score,
        confusion_matrix
    )
except ImportError as e:
    print(f"Error: Missing required library - {e}", file=sys.stderr)
    print("Please install: scikit-learn, numpy, pandas", file=sys.stderr)
    sys.exit(1)

print("✓ Libraries loaded successfully")

# ============================================
# 1. DATA LOADING
# ============================================
csv_path = '/app/data/dataset.csv'
if not os.path.exists(csv_path):
    print(f"Error: Dataset not found at {csv_path}", file=sys.stderr)
    sys.exit(1)

print(f"Loading dataset from {csv_path}...")
rows = []

with open(csv_path, 'r', newline='', encoding='utf-8') as f:
    reader = csv.DictReader(f)
    for row_num, row in enumerate(reader, 1):
        cleaned = {}
        for k, v in row.items():
            if v is None:
                cleaned[k] = ''
            else:
                cleaned[k] = v.strip()
        rows.append(cleaned)

print(f"✓ Loaded {len(rows)} raw rows")

# ============================================
# 2. DATA CLEANING
# ============================================
print("Cleaning data...")

# Remove rows with empty sender
rows = [r for r in rows if r.get('sender', '').strip() != '']
print(f"  - Removed rows with empty sender: {len(rows)} remain")

# Handle missing/invalid categories
valid_categories = {'spam', 'promo', 'social'}
for row in rows:
    category = row.get('category', '').strip().lower()
    if category not in valid_categories:
        row['category'] = 'social'

# Deduplicate based on sender + subject (keep first occurrence)
seen_keys = set()
deduped = []
for row in rows:
    key = (row.get('sender', '').strip(), row.get('subject', '').strip())
    if key not in seen_keys:
        seen_keys.add(key)
        deduped.append(row)

print(f"✓ After cleaning: {len(deduped)} rows (removed {len(rows) - len(deduped)} duplicates)")

# ============================================
# 3. FEATURE ENGINEERING
# ============================================
def encode_category(val):
    mapping = {'spam': 0, 'promo': 1, 'social': 2}
    return mapping.get(val.strip().lower(), 2)

# Prepare data
labels = [encode_category(row['category']) for row in deduped]
texts = [f"{row.get('sender', '')} {row.get('subject', '')} {row.get('body', '')}" 
         for row in deduped]

# ============================================
# 4. TRAIN/TEST SPLIT
# ============================================
n_total = len(deduped)
n_train = int(n_total * 0.8)

X_train = texts[:n_train]
y_train = labels[:n_train]
X_test = texts[n_train:]
y_test = labels[n_train:]

print(f"✓ Split: {n_train} training, {len(X_test)} test samples")

# ============================================
# 5. MODEL TRAINING
# ============================================
print("Training model...")

# TF-IDF Vectorizer
vectorizer = TfidfVectorizer(
    max_features=500,
    ngram_range=(1, 2),
    stop_words='english',
    min_df=2,
    max_df=0.95,
    sublinear_tf=True,
    lowercase=True,
    token_pattern=r'\b[a-zA-Z]{2,}\b',
)

# Logistic Regression
classifier = LogisticRegression(
    max_iter=2000,
    random_state=42,
    C=1.0,
    solver='lbfgs',
    multi_class='multinomial'
)

# Pipeline
pipeline = Pipeline([
    ('tfidf', vectorizer),
    ('clf', classifier),
])

pipeline.fit(X_train, y_train)
print("✓ Model training complete")

# ============================================
# 6. PREDICTION & METRICS
# ============================================
print("Making predictions...")
y_pred = pipeline.predict(X_test)

# Compute all metrics
accuracy = accuracy_score(y_test, y_pred)
precision_macro = precision_score(y_test, y_pred, average='macro', zero_division=0)
recall_macro = recall_score(y_test, y_pred, average='macro', zero_division=0)
f1_macro = f1_score(y_test, y_pred, average='macro', zero_division=0)
precision_weighted = precision_score(y_test, y_pred, average='weighted', zero_division=0)
recall_weighted = recall_score(y_test, y_pred, average='weighted', zero_division=0)
f1_weighted = f1_score(y_test, y_pred, average='weighted', zero_division=0)

# Confusion matrix
cm = confusion_matrix(y_test, y_pred, labels=[0, 1, 2])

# Calculate TP, FP, FN
tp = sum(cm[i][i] for i in range(3))
fp = sum(sum(cm[j][i] for j in range(3) if j != i) for i in range(3))
fn = sum(sum(cm[i][j] for j in range(3) if j != i) for i in range(3))

# ============================================
# 7. BUILD METRICS DICTIONARY
# ============================================
metrics = {
    'accuracy': round(float(accuracy), 4),
    'precision_macro': round(float(precision_macro), 4),
    'recall_macro': round(float(recall_macro), 4),
    'f1_macro': round(float(f1_macro), 4),
    'precision_weighted': round(float(precision_weighted), 4),
    'recall_weighted': round(float(recall_weighted), 4),
    'f1_weighted': round(float(f1_weighted), 4),
    'true_positives': int(tp),
    'false_positives': int(fp),
    'false_negatives': int(fn),
    'total_train': n_train,
    'total_test': len(X_test),
    'confusion_matrix': [[int(x) for x in row] for row in cm.tolist()],
}

# ============================================
# 8. SAVE OUTPUTS
# ============================================
# Save metrics.json
with open('/app/output/metrics.json', 'w', encoding='utf-8') as f:
    json.dump(metrics, f, indent=2)
    f.write('\n')
print("✓ Saved /app/output/metrics.json")

# Save predictions.csv
label_map = {0: 'spam', 1: 'promo', 2: 'social'}
test_indices = list(range(n_train, n_total))
test_indices_sorted = sorted(test_indices, key=lambda i: deduped[i].get('sender', ''))

with open('/app/output/predictions.csv', 'w', newline='', encoding='utf-8') as f:
    writer = csv.writer(f)
    writer.writerow(['sender', 'predicted_category'])
    
    for idx in test_indices_sorted:
        pred = y_pred[idx - n_train]
        writer.writerow([
            deduped[idx].get('sender', ''),
            label_map[pred]
        ])
print("✓ Saved /app/output/predictions.csv")

# ============================================
# 9. SUMMARY
# ============================================
print("\n" + "="*50)
print("PIPELINE COMPLETE")
print("="*50)
print(f"Accuracy:    {metrics['accuracy']:.4f}")
print(f"F1 (macro):  {metrics['f1_macro']:.4f}")
print(f"Precision:   {metrics['precision_macro']:.4f}")
print(f"Recall:      {metrics['recall_macro']:.4f}")
print(f"Training:    {metrics['total_train']} samples")
print(f"Testing:     {metrics['total_test']} samples")
print("="*50)
print("✓ All outputs saved to /app/output/")
print("="*50)

PYEOF

# Check if Python script succeeded
if [ $? -ne 0 ]; then
    echo -e "${RED}❌ Pipeline failed!${NC}"
    exit 1
fi

echo -e "${GREEN}✅ Pipeline completed successfully!${NC}"
