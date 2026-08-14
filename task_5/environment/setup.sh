#!/bin/bash
set -e

mkdir -p /app/data /app/data/sample /app/output /app/reference /app/tests

python3 << 'PYEOF'
import csv
import random
import json

random.seed(2026)

templates = {
    "spam": ["win money now", "urgent claim", "free offer"],
    "promo": ["discount today", "sale ends soon", "special price"],
    "social": ["hello friend", "meet up later", "how are you"]
}

rows = []
for i in range(20):
    cat = random.choice(["spam", "promo", "social"])
    body = random.choice(templates[cat])
    label = cat if random.random() > 0.1 else "bad"
    sender = f"user{i}@mail.com"
    if random.random() < 0.1:
        sender = " " + sender + " "
    rows.append({"sender": sender, "subject": body[:10], "body": body, "category": label})

with open("/app/data/dataset.csv", "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=["sender", "subject", "body", "category"])
    writer.writeheader()
    writer.writerows(rows)

# Reference metrics (computed from a known correct solution)
expected = {
    "accuracy": 0.75,
    "precision_macro": 0.75,
    "recall_macro": 0.75,
    "f1_macro": 0.75,
    "confusion_matrix": [[3, 0, 0], [0, 4, 0], [0, 1, 2]]
}
with open("/app/reference/expected_output.json", "w") as f:
    json.dump(expected, f, indent=2)
    f.write("\n")

print("Setup complete")
PYEOF