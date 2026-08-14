#!/bin/bash
set -e

mkdir -p /app/output

python3 << 'PYEOF'
import csv
import json
import sys
sys.path.insert(0, '/tmp/ml_venv/lib/python3.14/site-packages')
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, classification_report, confusion_matrix

csv_path = '/app/data/dataset.csv'
rows = []
with open(csv_path, 'r', newline='') as f:
    reader = csv.DictReader(f)
    for row in reader:
        cleaned = {}
        for k, v in row.items():
            cleaned[k] = v.strip() if isinstance(v, str) else v
        rows.append(cleaned)

seen = set()
deduped = []
for row in rows:
    key = (row['sender'], row['subject'], row['body'], row['category'])
    if key not in seen:
        seen.add(key)
        deduped.append(row)

def encode_category(val):
    v = val.lower()
    if v == 'spam':
        return 0
    elif v == 'promo':
        return 1
    elif v == 'social':
        return 2
    else:
        return 2

labels = [encode_category(row['category']) for row in deduped]
texts = [row['sender'] + ' ' + row['subject'] + ' ' + row['body'] for row in deduped]

n_total = len(deduped)
n_train = int(n_total * 0.8)

X_train_texts = texts[:n_train]
y_train = labels[:n_train]
X_test_texts = texts[n_train:]
y_test = labels[n_train:]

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

classifier = LogisticRegression(max_iter=2000, random_state=42, C=1.0, solver='lbfgs')

pipeline = Pipeline([
    ('tfidf', vectorizer),
    ('clf', classifier),
])

pipeline.fit(X_train_texts, y_train)
y_pred = pipeline.predict(X_test_texts)

accuracy = accuracy_score(y_test, y_pred)
precision_macro = precision_score(y_test, y_pred, average='macro')
recall_macro = recall_score(y_test, y_pred, average='macro')
f1_macro = f1_score(y_test, y_pred, average='macro')
precision_weighted = precision_score(y_test, y_pred, average='weighted')
recall_weighted = recall_score(y_test, y_pred, average='weighted')
f1_weighted = f1_score(y_test, y_pred, average='weighted')

cm = confusion_matrix(y_test, y_pred).tolist()

tp = sum(cm[i][i] for i in range(len(cm)))
fp = sum(sum(cm[j][i] for j in range(len(cm)) if j != i) for i in range(len(cm)))
fn = sum(sum(cm[i][j] for j in range(len(cm)) if j != i) for i in range(len(cm)))

metrics = {
    'accuracy': round(float(accuracy), 4),
    'precision_macro': round(float(precision_macro), 4),
    'recall_macro': round(float(recall_macro), 4),
    'f1_macro': round(float(f1_macro), 4),
    'precision_weighted': round(float(precision_weighted), 4),
    'recall_weighted': round(float(recall_weighted), 4),
    'f1_weighted': round(float(f1_weighted), 4),
    'total_train': n_train,
    'total_test': n_total - n_train,
    'total_samples': n_total,
    'confusion_matrix': cm,
}

with open('/app/output/metrics.json', 'w', encoding='utf-8') as f:
    json.dump(metrics, f, indent=2)
    f.write('\n')

test_indices = list(range(n_train, n_total))
test_indices.sort(key=lambda i: deduped[i]['sender'])

with open('/app/output/predictions.csv', 'w', newline='', encoding='utf-8') as f:
    writer = csv.writer(f)
    writer.writerow(['sender', 'predicted_category'])
    for i in test_indices:
        writer.writerow([deduped[i]['sender'], int(y_pred[i - n_train])])

print("Done")
PYEOF