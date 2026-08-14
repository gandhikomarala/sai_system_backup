#!/bin/bash
set -e

mkdir -p /app/output

python3 << 'PYEOF'
import csv
import json
import math
import re
from datetime import datetime, timezone

import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score

np.random.seed(42)

MISSING = {"", "n/a", "na", "null", "-", "missing", "nan", "unknown"}
BUILDING_CODE = {"B001": 0, "B002": 1, "B003": 2, "B004": 3, "B005": 4}


def parse_timestamp(raw):
    if raw is None:
        return None
    s = str(raw).strip()
    if re.fullmatch(r"\d{10,}", s):
        return int(s)
    for fmt in ("%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%d %H:%M:%S", "%d/%m/%Y %H:%M", "%b %d, %Y %H:%M"):
        try:
            dt = datetime.strptime(s, fmt).replace(tzinfo=timezone.utc)
            return int(dt.timestamp())
        except ValueError:
            continue
    return None


def parse_temp(raw):
    if raw is None:
        return None
    s = str(raw).strip()
    if s.lower() in MISSING:
        return None
    is_f = s.upper().endswith("F")
    s = s.rstrip("cCfF").strip()
    s = s.replace(",", ".")
    try:
        v = float(s)
    except ValueError:
        return None
    if is_f:
        v = (v - 32.0) * 5.0 / 9.0
    return v


def parse_humidity(raw):
    if raw is None:
        return None
    s = str(raw).strip()
    if s.lower() in MISSING:
        return None
    is_pct = s.endswith("%") or s.lower().endswith("pct")
    s = s.rstrip("%").strip()
    s = s.lower().replace("pct", "").replace(" ", "")
    s = s.replace(",", ".")
    try:
        v = float(s)
    except ValueError:
        return None
    if is_pct or v > 1.0:
        v = v / 100.0
    return v


def parse_occupancy(raw):
    if raw is None:
        return None
    s = str(raw).strip()
    if s.lower() in MISSING:
        return None
    s = s.lower().replace(" people", "").strip()
    try:
        return float(s)
    except ValueError:
        return None


def parse_consumption(raw):
    if raw is None:
        return None
    s = str(raw).strip()
    if s.lower() in MISSING:
        return None
    s = re.sub(r"\bkwh\b", "", s, flags=re.IGNORECASE).strip()
    s = s.replace("'", "")
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


csv_path = "/app/data/energy.csv"
rows = []
with open(csv_path, "r", newline="", encoding="utf-8") as f:
    reader = csv.DictReader(f)
    for r in reader:
        rows.append(r)

parsed = []
dropped_target = 0
for r in rows:
    epoch = parse_timestamp(r["timestamp_raw"])
    if epoch is None:
        continue
    consumption = parse_consumption(r["consumption_raw"])
    if consumption is None:
        dropped_target += 1
        continue
    parsed.append({
        "building_id": r["building_id"].strip().upper(),
        "epoch": epoch,
        "temp": parse_temp(r["temperature_raw"]),
        "humidity": parse_humidity(r["humidity_raw"]),
        "occupancy": parse_occupancy(r["occupancy_raw"]),
        "consumption": consumption,
    })

# dedup: same (building, epoch) -> keep first occurrence
seen = set()
deduped = []
duplicates_removed = 0
for p in parsed:
    key = (p["building_id"], p["epoch"])
    if key in seen:
        duplicates_removed += 1
        continue
    seen.add(key)
    deduped.append(p)

# impute medians per building (over non-missing values)
def per_building_median(attr):
    by_building = {}
    for p in deduped:
        if p[attr] is not None:
            by_building.setdefault(p["building_id"], []).append(p[attr])
    med = {b: float(np.median(v)) for b, v in by_building.items()}
    return med

med_temp = per_building_median("temp")
med_humidity = per_building_median("humidity")
imputed_temp = 0
imputed_humidity = 0
for p in deduped:
    if p["temp"] is None:
        p["temp"] = med_temp.get(p["building_id"], 20.0)
        imputed_temp += 1
    if p["humidity"] is None:
        p["humidity"] = med_humidity.get(p["building_id"], 0.5)
        imputed_humidity += 1
    if p["occupancy"] is None:
        p["occupancy"] = 0.0

records = []
for p in deduped:
    dt = datetime.fromtimestamp(p["epoch"], tz=timezone.utc)
    hour = dt.hour
    dow = dt.weekday()
    month = dt.month
    records.append({
        "features": [
            math.sin(2.0 * math.pi * hour / 24.0),
            math.cos(2.0 * math.pi * hour / 24.0),
            math.sin(2.0 * math.pi * dow / 7.0),
            math.cos(2.0 * math.pi * dow / 7.0),
            1.0 if dow >= 5 else 0.0,
            math.sin(2.0 * math.pi * (month - 1) / 12.0),
            math.cos(2.0 * math.pi * (month - 1) / 12.0),
            p["temp"],
            p["humidity"],
            p["occupancy"],
            BUILDING_CODE.get(p["building_id"], 0),
        ],
        "target": p["consumption"],
        "epoch": p["epoch"],
        "building_id": p["building_id"],
    })

# chronological split: sort by timestamp ascending, first 80% train
records.sort(key=lambda x: x["epoch"])
n = len(records)
n_train = int(n * 0.8)
train = records[:n_train]
test = records[n_train:]

X_train = np.array([r["features"] for r in train], dtype=float)
y_train = np.array([r["target"] for r in train], dtype=float)
X_test = np.array([r["features"] for r in test], dtype=float)
y_test = np.array([r["target"] for r in test], dtype=float)

model = RandomForestRegressor(n_estimators=250, max_depth=10, min_samples_leaf=2, random_state=42, n_jobs=1)
model.fit(X_train, y_train)
y_pred = model.predict(X_test)

rmse = math.sqrt(mean_squared_error(y_test, y_pred))
mae = mean_absolute_error(y_test, y_pred)
r2 = r2_score(y_test, y_pred)

metrics = {
    "rmse": round(float(rmse), 4),
    "mae": round(float(mae), 4),
    "r2": round(float(r2), 4),
    "total_train": n_train,
    "total_test": n - n_train,
    "total_rows": n,
    "duplicates_removed": duplicates_removed,
    "dropped_target": dropped_target,
    "imputed_temp": imputed_temp,
    "imputed_humidity": imputed_humidity,
}

with open("/app/output/metrics.json", "w", encoding="utf-8") as f:
    json.dump(metrics, f, indent=2)
    f.write("\n")

predictions = sorted(
    [(r["epoch"], r["building_id"], pred) for r, pred in zip(test, y_pred)],
    key=lambda x: (x[0], x[1]),
)
with open("/app/output/predictions.csv", "w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(["epoch", "building_id", "predicted_consumption"])
    for epoch, bid, pred in predictions:
        writer.writerow([epoch, bid, format(pred, ".2f")])

print("Done")
PYEOF
