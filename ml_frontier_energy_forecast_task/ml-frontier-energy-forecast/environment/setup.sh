#!/bin/bash
set -e

mkdir -p /app/data /app/output

python3 << 'PYEOF'
import csv
import os
import random

random.seed(2028)

BUILDINGS = ["B001", "B002", "B003", "B004", "B005"]


def messy_timestamp(epoch):
    import datetime
    dt = datetime.datetime.fromtimestamp(epoch, tz=datetime.timezone.utc)
    roll = random.random()
    if roll < 0.20:
        return str(int(epoch))
    if roll < 0.45:
        return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    if roll < 0.65:
        return dt.strftime("%Y-%m-%d %H:%M:%S")
    if roll < 0.85:
        return dt.strftime("%d/%m/%Y %H:%M")
    return dt.strftime("%b %d, %Y %H:%M")


def messy_temp(celsius):
    roll = random.random()
    if roll < 0.35:
        return "{:.1f}".format(celsius)
    if roll < 0.50:
        eu = "{:.1f}".format(celsius).replace(".", ",")
        return eu + " C"
    if roll < 0.70:
        fahr = celsius * 9.0 / 5.0 + 32.0
        return "{:.1f} F".format(fahr)
    if roll < 0.80:
        fahr = celsius * 9.0 / 5.0 + 32.0
        return "{:.1f}F".format(fahr)
    if roll < 0.90:
        eu = "{:.1f}".format(celsius).replace(".", ",")
        return eu
    return "{:.2f}".format(celsius)


def messy_humidity(fraction):
    roll = random.random()
    if roll < 0.40:
        return "{:.0f}%".format(fraction * 100)
    if roll < 0.60:
        return "{:.4f}".format(fraction)
    if roll < 0.75:
        return "{:.0f} pct".format(fraction * 100)
    return "{:.2f}".format(fraction)


def messy_occupancy(value):
    roll = random.random()
    if roll < 0.30:
        return "{} people".format(value)
    if roll < 0.50:
        return str(value)
    return "{}.0".format(value)


def messy_consumption(value):
    roll = random.random()
    if roll < 0.30:
        return "{:,.1f}".format(value)
    if roll < 0.50:
        return "{:.1f}".format(value) + " kWh"
    if roll < 0.65:
        eu = "{:,.1f}".format(value).replace(",", "X").replace(".", ",").replace("X", ".")
        return eu
    if roll < 0.80:
        return "{:.2e}".format(value)
    return "{:,.1f}".format(value).replace(",", "'")


rows = []
n_base = 300
for i in range(n_base):
    building = random.choice(BUILDINGS)
    epoch = random.randint(1577836800, 1719792000)
    base = {"B001": 22.0, "B002": 24.0, "B003": 20.0, "B004": 26.0, "B005": 18.0}[building]
    temp = round(base + random.uniform(-6.0, 6.0), 1)
    humidity = round(random.uniform(0.30, 0.85), 4)
    occupancy = random.randint(0, 120)
    consumption = round(max(0.0, (temp - 18.0) * 12.0 + humidity * 40.0 + occupancy * 0.8 + random.uniform(-15.0, 15.0)), 1)
    rows.append({
        "building_id": building,
        "timestamp_raw": messy_timestamp(epoch),
        "temperature_raw": messy_temp(temp),
        "humidity_raw": messy_humidity(humidity),
        "occupancy_raw": messy_occupancy(occupancy),
        "consumption_raw": messy_consumption(consumption),
    })

# duplicate readings (same building + timestamp, keep first)
for i in range(20):
    src = rows[random.randint(0, n_base - 1)]
    dup = dict(src)
    rows.append(dup)

# missing values
for i in range(25):
    r = rows[random.randint(0, len(rows) - 1)]
    r["temperature_raw"] = random.choice(["", "N/A", "NA", "null", "-"])
for i in range(15):
    r = rows[random.randint(0, len(rows) - 1)]
    r["humidity_raw"] = random.choice(["", "missing", "NaN"])
for i in range(12):
    r = rows[random.randint(0, len(rows) - 1)]
    r["occupancy_raw"] = random.choice(["", "unknown", "-"])
for i in range(10):
    r = rows[random.randint(0, len(rows) - 1)]
    r["consumption_raw"] = random.choice(["", "N/A", "NULL"])

random.shuffle(rows)

os.makedirs("/app/data", exist_ok=True)
with open("/app/data/energy.csv", "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=["building_id", "timestamp_raw", "temperature_raw", "humidity_raw", "occupancy_raw", "consumption_raw"])
    writer.writeheader()
    writer.writerows(rows)

print("Dataset generated: {} rows".format(len(rows)))
PYEOF
echo "Setup complete"
