#!/bin/bash
set -e

mkdir -p /app/output

python3 << 'PYEOF'
import csv
import json
import sys
sys.path.insert(0, '/tmp/ml_venv/lib/python3.14/site-packages')
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score

np.random.seed(42)

csv_path = '/app/data/dataset.csv'
rows = []
with open(csv_path, 'r', newline='') as f:
    reader = csv.DictReader(f)
    for row in reader:
        rows.append(row)

for row in rows:
    for k in row:
        if isinstance(row[k], str):
            row[k] = row[k].strip()

seen = set()
deduped = []
for row in rows:
    key = tuple(row[k] for k in ['customer_id', 'age', 'tenure', 'score', 'monthly_charges', 'total_charges', 'churn'])
    if key not in seen:
        seen.add(key)
        deduped.append(row)

scores = []
for row in deduped:
    s = row['score']
    if s == '':
        scores.append(None)
        continue
    s_clean = s.replace(',', '')
    try:
        val = float(s_clean)
        val = max(0.0, min(100.0, val))
        scores.append(val)
    except ValueError:
        scores.append(None)

def median_valid(vals):
    valid = [v for v in vals if v is not None]
    return float(np.median(valid)) if valid else 0.0

score_median = median_valid(scores)
for i in range(len(scores)):
    if scores[i] is None:
        scores[i] = score_median

ages = [int(row['age']) for row in deduped]
tenures = [int(row['tenure']) for row in deduped]
monthly_charges = [float(row['monthly_charges']) for row in deduped]
total_charges = [float(row['total_charges']) for row in deduped]
churns = [row['churn'] for row in deduped]

def encode_churn(val):
    v = val.lower()
    if v in ('yes', 'y', 'true', '1'):
        return 1
    elif v in ('no', 'n', 'false', '0'):
        return 0
    else:
        if v.startswith('y'):
            return 1
        elif v.startswith('n'):
            return 0
        return 0

labels = [encode_churn(c) for c in churns]
n_total = len(deduped)
n_train = int(n_total * 0.8)

X_train = np.array([[ages[i], tenures[i], scores[i], monthly_charges[i], total_charges[i]] for i in range(n_train)], dtype=float)
y_train = np.array(labels[:n_train])
X_test = np.array([[ages[i], tenures[i], scores[i], monthly_charges[i], total_charges[i]] for i in range(n_train, n_total)], dtype=float)
y_test = np.array(labels[n_train:])

model = LogisticRegression(max_iter=1000, random_state=42)
model.fit(X_train, y_train)
y_pred = model.predict(X_test)
y_proba = model.predict_proba(X_test)

accuracy = accuracy_score(y_test, y_pred)
precision_w = precision_score(y_test, y_pred, average='weighted')
recall_w = recall_score(y_test, y_pred, average='weighted')
f1_w = f1_score(y_test, y_pred, average='weighted')

tp = int(np.sum((y_pred == 1) & (y_test == 1)))
tn = int(np.sum((y_pred == 0) & (y_test == 0)))
fp = int(np.sum((y_pred == 1) & (y_test == 0)))
fn = int(np.sum((y_pred == 0) & (y_test == 1)))

metrics = {
    'accuracy': round(float(accuracy), 4),
    'precision_weighted': round(float(precision_w), 4),
    'recall_weighted': round(float(recall_w), 4),
    'f1_weighted': round(float(f1_w), 4),
    'total_train': n_train,
    'total_test': n_total - n_train,
    'true_positives': tp,
    'true_negatives': tn,
    'false_positives': fp,
    'false_negatives': fn,
}

with open('/app/output/metrics.json', 'w', encoding='utf-8') as f:
    json.dump(metrics, f, indent=2)
    f.write('\n')

test_indices = list(range(n_train, n_total))
test_indices.sort(key=lambda i: deduped[i]['customer_id'])

with open('/app/output/predictions.csv', 'w', newline='', encoding='utf-8') as f:
    writer = csv.writer(f)
    writer.writerow(['customer_id', 'predicted_churn'])
    for i in test_indices:
        pred_class = int(y_pred[i - n_train])
        writer.writerow([deduped[i]['customer_id'], pred_class])

print("Done")
PYEOF