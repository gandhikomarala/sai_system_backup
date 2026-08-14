#!/bin/bash
set -e

# Part 1: Model fingerprint from layer weights
total=0
while IFS= read -r -d '' f; do
    content=$(cat "$f" | tr -d '[:space:]')
    [[ -z "$content" ]] && continue
    if [[ "$content" =~ ^0x[0-9a-fA-F]+$ ]]; then
        val=$((content))
    elif [[ "$content" =~ ^0b[01]+$ ]]; then
        bin="${content#0b}"
        val=$((2#$bin))
    elif [[ "$content" =~ ^0o[0-7]+$ ]]; then
        oct="${content#0o}"
        val=$((8#$oct))
    elif [[ "$content" =~ ^0O[0-7]+$ ]]; then
        oct="${content#0O}"
        val=$((8#$oct))
    elif [[ "$content" =~ ^0[0-7]+$ ]]; then
        val=$((content))
    elif [[ "$content" =~ ^[0-9]+$ ]]; then
        val=$((content))
    else
        val=0
    fi
    total=$((total + val))
done < <(find /app/puzzle -type f -print0)
mkdir -p /app
echo "$total" > /app/key.txt

# Part 2: Inference and evaluation
python3 << 'PYEOF'
import csv
import json
import os

input_path = '/app/data/transactions.log'
output_csv = '/app/output/predictions.csv'
output_json = '/app/output/metrics.json'
os.makedirs('/app/output', exist_ok=True)

# Read model fingerprint
with open('/app/key.txt') as f:
    fingerprint = int(f.read().strip())
threshold = fingerprint / 1000.0

def parse_score(raw):
    s = raw.strip()
    s = s.replace('\u00a0', ' ')
    if ',' in s and '.' in s:
        s = s.replace('.', '').replace(',', '.')
    elif ',' in s:
        s = s.replace(',', '.')
    try:
        return float(s)
    except ValueError:
        return 0.0

records = {}
with open(input_path, 'r', encoding='utf-8') as f:
    for line in f:
        line = line.rstrip('\n').rstrip('\r')
        stripped = line.strip()
        if not stripped or stripped.startswith('#'):
            continue
        parts = stripped.split('|')
        if len(parts) < 5:
            continue
        rec_id = parts[0].strip()
        timestamp = parts[1].strip()
        score_raw = parts[2].strip()
        true_label = parts[3].strip()
        description = '|'.join(parts[4:]).strip()

        score = parse_score(score_raw)
        description = description.replace('\u00a0', ' ')

        records[rec_id] = {
            'id': rec_id,
            'score': score,
            'true_label': true_label,
            'description': description,
        }

# Apply model: threshold classification
tp = fp = fn = tn = 0
with open(output_csv, 'w', newline='', encoding='utf-8') as f:
    writer = csv.writer(f)
    writer.writerow(['id', 'score', 'predicted_label', 'true_label'])
    for rec_id in records:
        r = records[rec_id]
        score = r['score']
        predicted = 'purchase' if score >= threshold else 'refund'
        writer.writerow([r['id'], f"{score:.2f}", predicted, r['true_label']])

        if predicted == 'purchase' and r['true_label'] == 'purchase':
            tp += 1
        elif predicted == 'purchase' and r['true_label'] == 'refund':
            fp += 1
        elif predicted == 'refund' and r['true_label'] == 'purchase':
            fn += 1
        elif predicted == 'refund' and r['true_label'] == 'refund':
            tn += 1

total_records = len(records)
accuracy = round((tp + tn) / total_records, 2)
precision = round(tp / (tp + fp), 2) if (tp + fp) > 0 else 0.0
recall_val = round(tp / (tp + fn), 2) if (tp + fn) > 0 else 0.0
f1 = 0.0
if (precision + recall_val) > 0:
    f1 = round(2 * precision * recall_val / (precision + recall_val), 2)

json_str = (
    '{\n'
    f'  "accuracy": {accuracy:.2f},\n'
    f'  "precision": {precision:.2f},\n'
    f'  "recall": {recall_val:.2f},\n'
    f'  "f1": {f1:.2f},\n'
    f'  "threshold": {threshold:.2f},\n'
    f'  "total_records": {total_records}\n'
    '}\n'
)
with open(output_json, 'w', encoding='utf-8') as f:
    f.write(json_str)

print(f"TP={tp} FP={fp} FN={fn} TN={tn}")
print(f"Accuracy={accuracy} Precision={precision} Recall={recall_val} F1={f1}")
PYEOF
