#!/bin/bash
set -e

mkdir -p /app/output

python3 << 'PYEOF'
import csv
import json
import math
import os
import sys
sys.path.insert(0, '/tmp/ml_venv/lib/python3.14/site-packages')
import numpy as np
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score

np.random.seed(42)

csv_path = '/app/data/housing.csv'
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
    key = (row['sqft'], row['bedrooms'], row['age'], row['price'], row['category'], row['zipcode'])
    if key not in seen:
        seen.add(key)
        deduped.append(row)

def parse_sqft(val):
    v = val.replace('$', '').replace(',', '').strip()
    try:
        return float(v)
    except ValueError:
        return None

def parse_age(val):
    v = val.strip()
    v = v.replace(' years old', '').strip()
    v = v.replace(' years', '').strip()
    try:
        return float(v)
    except ValueError:
        return None

def parse_price(val):
    v = val.replace('$', '').replace(',', '').strip()
    v = v.lstrip()
    try:
        return float(v)
    except ValueError:
        return None

sqfts = [parse_sqft(r['sqft']) for r in deduped]
bedrooms = [float(r['bedrooms']) for r in deduped]
ages = [parse_age(r['age']) for r in deduped]
prices = [parse_price(r['price']) for r in deduped]

ages = [-1 if v is None else v for v in ages]

valid_sqft = [v for v in sqfts if v is not None]
median_sqft = np.median(valid_sqft)
sqfts = [median_sqft if v is None else v for v in sqfts]

valid_prices = [v for v in prices if v is not None]
median_price = np.median(valid_prices)
prices = [median_price if v is None else v for v in prices]

log_sqfts = [math.log(s) for s in sqfts]
sqft_bedroom = [s * b for s, b in zip(sqfts, bedrooms)]

features = list(zip(sqfts, bedrooms, ages, log_sqfts, sqft_bedroom))

n_total = len(deduped)
n_train = int(n_total * 0.8)

X_train = np.array(features[:n_train], dtype=float)
y_train = np.array(prices[:n_train], dtype=float)
X_test = np.array(features[n_train:], dtype=float)
y_test = np.array(prices[n_train:], dtype=float)

pipeline = Pipeline([
    ('scaler', StandardScaler()),
    ('reg', Ridge(alpha=1.0, random_state=42)),
])
pipeline.fit(X_train, y_train)
y_pred = pipeline.predict(X_test)

rmse = math.sqrt(mean_squared_error(y_test, y_pred))
mae = mean_absolute_error(y_test, y_pred)
r2 = r2_score(y_test, y_pred)

metrics = {
    'rmse': round(float(rmse), 4),
    'mae': round(float(mae), 4),
    'r2': round(float(r2), 4),
    'total_train': n_train,
    'total_test': n_total - n_train,
    'total_samples': n_total,
}

with open('/app/output/metrics.json', 'w', encoding='utf-8') as f:
    json.dump(metrics, f, indent=2)
    f.write('\n')

test_indices = list(range(n_train, n_total))
test_indices.sort(key=lambda i: str(deduped[i]['zipcode']))

with open('/app/output/predictions.csv', 'w', newline='', encoding='utf-8') as f:
    writer = csv.writer(f)
    writer.writerow(['zipcode', 'predicted_price'])
    for i in test_indices:
        writer.writerow([str(deduped[i]['zipcode']), f'{y_pred[i - n_train]:.2f}'])

print("Done")
PYEOF