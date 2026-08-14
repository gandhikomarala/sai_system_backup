#!/bin/bash
set -e

mkdir -p /app/puzzle /app/puzzle/a /app/puzzle/b /app/puzzle/c/d /app/output /app/data

python3 /dev/stdin << 'PYEOF'
import os

puzzle = '/app/puzzle'

files = [
    ("a b.txt", "5"),
    ("var$tmp.txt", "0xA"),
    ("test[1].txt", "077"),
    ("data;file.txt", "0b1101"),
    ("simple.txt", "12"),
    ("link_target.txt", "8"),
    ("-v", "0xFF"),
    ("--opts", "0b1111"),
    ("hidden", "0x10"),
    ("zero.txt", "0"),
    ("empty.txt", ""),
    ("bad.txt", "not a number"),
    ("trail.txt", "42"),
    ("nested.txt", "0x1F"),
    ("spaces.txt", "0x2A"),
    ("a/first.txt", "0b1010"),
    ("a/second.txt", "0x1E"),
    ("a/third.txt", "0o123"),
    ("a/fourth.txt", "0b1001"),
    ("a/fifth.txt", "0x0F"),
    ("b/alpha.txt", "0x7F"),
    ("b/beta.txt", "0b110011"),
    ("b/gamma.txt", "0o456"),
    ("b/delta.txt", "100"),
    ("c/d/one.txt", "0xAB"),
    ("c/d/two.txt", "0b111111"),
    ("c/d/three.txt", "0o777"),
    ("c/d/four.txt", "255"),
    ("c/d/five.txt", "0b10000000"),
    ("c/d/dot.file.txt", "0xCAFE"),
    ("file with spaces and\ttabs.txt", "0xBEEF"),
    ("-option-like", "0b1010101010"),
    ("--double-dash.txt", "0xDEAD"),
    ("weird;chars;here.txt", "0o666"),
    ("[bracket-test].txt", "0b11001100"),
    ("{brace}.txt", "0x1C"),
    ("(parens).txt", "0o444"),
    ("'quotes'.txt", "0b11110000"),
    ('"dblquotes".txt', "0x2D"),
    ("trailing_newline.txt", "0b101\n"),
    ("whitespace_around.txt", "  0x1A  "),
]

for name, content in files:
    path = os.path.join(puzzle, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w') as f:
        f.write(str(content))

os.symlink("link_target.txt", os.path.join(puzzle, "link1"))
os.symlink("link_target.txt", os.path.join(puzzle, "a", "link2"))
os.symlink("../link_target.txt", os.path.join(puzzle, "c", "link3"))
os.symlink("nested.txt", os.path.join(puzzle, "b", "link4"))
os.symlink("nonexistent", os.path.join(puzzle, "broken_link"))

def parse_number(s):
    s = s.strip()
    if not s:
        return 0
    if s.startswith("0x") or s.startswith("0X"):
        try: return int(s, 16)
        except: return 0
    if s.startswith("0b") or s.startswith("0B"):
        try: return int(s, 2)
        except: return 0
    if s.startswith("0o") or s.startswith("0O"):
        try: return int(s, 8)
        except: return 0
    if len(s) > 1 and s.startswith("0") and s[1:].isdigit():
        try: return int(s, 8)
        except: return 0
    if s.lstrip('-+').isdigit():
        try: return int(s)
        except: return 0
    return 0

key_total = sum(parse_number(str(c)) for _, c in files)
print(f"Expected key: {key_total}")

# ML Inference Log Records
# Format: ID | TIMESTAMP | CONFIDENCE | PREDICTION | MODEL_NAME
all_records = [
    ("PRED-001", "2026-01-10T08:30:00Z", "0.85", "positive", "gpt-v3"),
    (" PRED-001", "2026-01-10T12:00:00Z", "0.92", "positive", "gpt-v3 (updated)"),
    ("PRED-002", "2026-01-10T09:15:00Z", "0,45", "negative", "bert-base"),
    ("PRED-003", "2026-01-10T10:00:00Z", "0.75", "positive", "resnet-50  "),
    ("PRED-004", "2026-01-10T10:30:00Z", "0.95", "negative", "xg\u00a0boost"),
    ("PRED-005", "2026-01-10T11:00:00Z", "0,82", "positive", "random_forest"),
    ("PRED-006", "2026-01-10T12:30:00Z", "0.88", "positive", "trap|model|pipe"),
    ("PRED-007", "2026-01-10T13:00:00Z", "0.91,45", "positive", "neural_net_v2"),
    ("PRED-008", "2026-01-10T14:00:00Z", "0.55", "negative", "baseline"),
    ("PRED-009", "2026-01-10T15:00:00Z", "85%", "positive", "gpt-v4"),
    ("PRED-010", "2026-01-10T16:00:00Z", "92,5%", "positive", "bert-large"),
    ("PRED-011", "2026-01-10T17:00:00Z", "1.234,56", "positive", "transformer-xl"),
    ("PRED-012", "2026-01-10T18:00:00Z", "1.000,00%", "negative", "decision_tree"),
    ("PRED-013", "2026-01-10T19:00:00Z", "0.99", "positive", "lstm-v3"),
    (" PRED-003", "2026-01-10T20:00:00Z", "0.88", "positive", "resnet-101"),
    ("PRED-001", "2026-01-10T21:00:00Z", "0.95", "positive", "gpt-v3-final"),
    ("PRED-014", "2026-01-11T08:00:00Z", "0.42", "negative", "naive_bayes"),
    ("PRED-015", "2026-01-11T09:00:00Z", "12,345%", "positive", "svm_rbf"),
    ("PRED-016", "2026-01-11T10:00:00Z", "1.234.567,89%", "negative", "ensemble_v1"),
    ("PRED-017", "2026-01-11T11:00:00Z", "0.50", "negative", "logistic_reg"),
    ("PRED-018", "2026-01-11T12:00:00Z", "0.78", "positive", "cnn_v2"),
    ("PRED-019", "2026-01-11T13:00:00Z", "0,65", "negative", "knn_k5"),
    ("PRED-020", "2026-01-11T14:00:00Z", "0.88", "positive", "resnet-50"),
    ("PRED-021", "2026-01-11T15:00:00Z", "0.77", "positive", "mobilenet"),
    ("PRED-022", "2026-01-11T16:00:00Z", "50%", "negative", "baseline_v2"),
    ("PRED-023", "2026-01-11T17:00:00Z", "0.99", "positive", "gpt-v5"),
    ("PRED-024", "2026-01-11T18:00:00Z", "10.000,00", "negative", "distilbert"),
    ("PRED-025", "2026-01-11T19:00:00Z", "3.333,33%", "positive", "vit_base"),
    ("PRED-026", "2026-01-12T08:00:00Z", "0.88", "negative", "yolov5"),
    ("PRED-027", "2026-01-12T09:00:00Z", "0.50", "positive", "ssd_mobilenet"),
    ("PRED-028", "2026-01-12T10:00:00Z", "0,90", "positive", "faster_rcnn"),
    (" PRED-028", "2026-01-12T11:00:00Z", "1.000,00", "positive", "updated_model"),
    ("PRED-029", "2026-01-12T12:00:00Z", "0.15", "negative", "weak_learner"),
    ("PRED-030", "2026-01-12T13:00:00Z", "0.00", "negative", "random_guess"),
    ("PRED-031", "2026-01-12T14:00:00Z", "100.000,00%", "positive", "ensemble_v2"),
    ("PRED-008", "2026-01-12T15:00:00Z", "0.75", "negative", "baseline_v3"),
]

lines = [
    '# ML Inference Export - Model Registry',
    '# Generated from mainframe dump on 2026-01-15',
    '# Format: ID|TIMESTAMP|CONFIDENCE|PREDICTION|MODEL_NAME',
    '# Confidence may use European formatting (comma as decimal, dot as thousands)',
    '# Fields may contain trailing whitespace - trim all fields',
]

for rec in all_records:
    lines.append('|'.join(rec))

lines.append('')
with open('/app/data/inference.log', 'w', encoding='utf-8') as f:
    f.write('\n'.join(lines))

print(f"Total raw records: {len(all_records)}")

def clean_confidence(raw):
    s = raw.strip()
    if s.endswith('%'):
        s = s[:-1]
        # Convert percentage to decimal
        if ',' in s:
            if '.' in s:
                s = s.replace('.', '').replace(',', '.')
            else:
                s = s.replace(',', '.')
        try:
            val = float(s) / 100.0
            return round(val, 2)
        except:
            return 0.00
    if ',' in s:
        if '.' in s:
            s = s.replace('.', '').replace(',', '.')
        else:
            s = s.replace(',', '.')
    try:
        return round(float(s), 2)
    except:
        return 0.00

seen = {}
for rec in all_records:
    id_ = rec[0].strip()
    confidence = clean_confidence(rec[2])
    seen[id_] = {
        'id': id_,
        'confidence': confidence,
        'prediction': rec[3].strip(),
        'model_name': rec[4].strip(),
    }

confidences = [v['confidence'] for v in seen.values()]
correct = sum(1 for v in seen.values() if v['prediction'] == 'positive')
count = len(confidences)
total = round(sum(confidences), 2)
avg = round(total / count, 2)
sorted_c = sorted(confidences)
n = len(sorted_c)
if n % 2 == 1:
    median = round(sorted_c[n // 2], 2)
else:
    median = round((sorted_c[n//2 - 1] + sorted_c[n//2]) / 2, 2)

from collections import Counter
model_counts = Counter(v['model_name'] for v in seen.values())
most_used = min(model_counts, key=lambda x: (-model_counts[x], x))

print(f"total_predictions: {count}")
print(f"correct_predictions: {correct}")
print(f"average_confidence: {avg}")
print(f"median_confidence: {median}")
print(f"most_used_model: {most_used}")
PYEOF
