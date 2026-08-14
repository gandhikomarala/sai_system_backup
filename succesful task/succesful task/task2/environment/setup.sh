#!/bin/bash
set -e

mkdir -p /app/data /app/output

python3 << 'PYEOF'
import csv
import random
import os

random.seed(2026)

fieldnames = ['customer_id', 'age', 'tenure', 'score', 'monthly_charges', 'total_charges', 'churn']

rows = []
for i in range(200):
    customer_id = f"CUST-{i+1:04d}"
    age = random.randint(18, 75)
    tenure = random.randint(0, 72)
    raw_score = random.choice([
        round(random.uniform(0, 100), 2),
        f"{round(random.uniform(0, 100), 2):,}",
        str(random.uniform(0, 500)),
        "",
    ])
    monthly_charges = round(random.uniform(20, 150), 2)
    total_charges = round(monthly_charges * tenure * random.uniform(0.8, 1.2), 2) if tenure > 0 else 0.0
    churn_val = random.choice(["Yes", "yes", "YES", "Yes ", " yEs ", "No", "no", "NO", "No ", "nO ", ""])
    if i > 0 and random.random() < 0.15:
        src = random.randint(0, max(0, i - 1))
        if src < len(rows):
            base = dict(rows[src])
            base["customer_id"] = f"CUST-{i+1:04d}"
            if random.random() < 0.3:
                base["churn"] = random.choice(["Yes", "yes", "YES", "No", "no", "NO"])
            rows.append(base)
            continue
    if random.random() < 0.1:
        customer_id = f" {customer_id} "
    row = {
        "customer_id": customer_id,
        "age": age,
        "tenure": tenure,
        "score": str(raw_score),
        "monthly_charges": f"{monthly_charges:.2f}",
        "total_charges": f"{total_charges:.2f}",
        "churn": churn_val,
    }
    rows.append(row)

os.makedirs('/app/data', exist_ok=True)
with open('/app/data/dataset.csv', 'w', newline='') as f:
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()
    for row in rows:
        writer.writerow(row)

print("Dataset generated")
PYEOF

echo "Setup complete"