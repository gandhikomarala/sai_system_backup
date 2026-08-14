#!/bin/bash
set -e

mkdir -p /app/output

python3 << 'PYEOF'
import os
import csv
import json
import math

saves_dir = '/app/saves'
data_dir = '/app/data'
output_dir = '/app/output'
os.makedirs(output_dir, exist_ok=True)

files = []
for root, dirs, filenames in os.walk(saves_dir):
    for fname in filenames:
        fpath = os.path.join(root, fname)
        relpath = os.path.relpath(fpath, saves_dir)
        if os.path.islink(fpath):
            continue
        if not os.path.isfile(fpath):
            continue
        files.append((relpath, fpath))

files.sort(key=lambda x: x[0].encode('utf-8'))

def decode_value(content, ext):
    stripped = content.strip()
    if not stripped:
        return 0
    if ext == '.zer':
        return 0
    if ext == '.raw':
        return sum(ord(c) for c in stripped)

    is_neg = ext == '.neg'
    sign = -1 if is_neg else 1

    if ext == '.mix':
        total = 0
        for line in stripped.split('\n'):
            line = line.strip()
            if not line or ':' not in line:
                continue
            enc, _, val = line.partition(':')
            val = val.strip()
            enc = enc.strip().lower()
            if not val:
                continue
            try:
                if enc == 'hex':
                    total += int(val, 16)
                elif enc == 'bin':
                    total += int(val, 2)
                elif enc == 'oct':
                    total += int(val, 8)
                elif enc == 'dec':
                    total += int(val)
            except ValueError:
                pass
        return total

    # .neg auto-detects content format
    if ext == '.neg':
        for base in (16, 2, 8, 10):
            try:
                return sign * int(stripped, base)
            except ValueError:
                continue
        return 0

    base_map = {'.hex': 16, '.bin': 2, '.oct': 8, '.dec': 10}
    base = base_map.get(ext)
    if base is not None:
        try:
            return sign * int(stripped, base)
        except ValueError:
            return 0

    return 0

composite_key = 0
for idx, (relpath, fpath) in enumerate(files):
    ext = os.path.splitext(relpath)[1]
    with open(fpath, 'r', encoding='utf-8', errors='replace') as f:
        content = f.read()
    val = decode_value(content, ext)
    composite_key += val * (idx + 1)

with open(os.path.join(output_dir, 'integrity.bin'), 'w', newline='') as f:
    f.write(str(composite_key))

threshold = composite_key / 10000.0

trajectories = []
with open(os.path.join(data_dir, 'trajectories.txt'), 'r', encoding='utf-8') as f:
    for line in f:
        line = line.rstrip('\n').rstrip('\r')
        stripped = line.strip()
        if not stripped or stripped.startswith('#'):
            continue
        parts = stripped.split()
        if len(parts) < 4:
            continue
        trial_id = parts[0].strip()
        try:
            v = float(parts[1])
            theta_deg = float(parts[2])
            target = float(parts[3])
        except ValueError:
            continue
        theta_rad = math.radians(theta_deg)
        R = (v * v * math.sin(2 * theta_rad)) / 9.81
        within = abs(R - target) <= 0.1
        above = R >= threshold
        verdict = 'hit' if (within and above) else 'miss'
        trajectories.append((trial_id, R, verdict))

trajectories.sort(key=lambda x: x[0])

with open(os.path.join(output_dir, 'results.csv'), 'w', newline='', encoding='utf-8') as f:
    writer = csv.writer(f)
    writer.writerow(['trial_id', 'range', 'verdict'])
    for tid, R, verdict in trajectories:
        writer.writerow([tid, f'{R:.6f}', verdict])

total_trials = len(trajectories)
hits = sum(1 for t in trajectories if t[2] == 'hit')
misses = total_trials - hits
hit_rate = round(hits / total_trials, 2) if total_trials > 0 else 0.0

json_obj = {
    'composite_key': composite_key,
    'total_trials': total_trials,
    'hits': hits,
    'misses': misses,
    'hit_rate': hit_rate
}
with open(os.path.join(output_dir, 'forensic.json'), 'w', encoding='utf-8') as f:
    json.dump(json_obj, f, indent=2)
    f.write('\n')

print(f"Composite key: {composite_key}, Threshold: {threshold}, Hits: {hits}, Misses: {misses}")
PYEOF
