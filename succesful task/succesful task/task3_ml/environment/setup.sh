#!/bin/bash
set -e

mkdir -p /app/data /app/output

python3 << 'PYEOF'
import csv
import random
import os

random.seed(2026)

rows = []
categories = ["low", "medium", "high"]

for i in range(240):
    sqft_raw = round(random.uniform(400, 6000), 1)
    roll = random.random()
    if roll < 0.10:
        sqft_str = "${:,.1f}".format(sqft_raw)
    elif roll < 0.15:
        sqft_str = "{:.2e}".format(sqft_raw)
    elif roll < 0.45:
        sqft_str = "{:,.1f}".format(sqft_raw)
    else:
        sqft_str = str(sqft_raw)

    bedrooms = random.randint(1, 6)

    age_raw = round(random.uniform(0, 50), 1)
    age_roll = random.random()
    if age_roll < 0.08:
        age_str = ""
    elif age_roll < 0.18:
        age_str = "{} years".format(age_raw)
    elif age_roll < 0.28:
        age_str = "{} years old".format(age_raw)
    elif age_roll < 0.36:
        age_str = " {} ".format(age_raw)
    else:
        age_str = str(age_raw)

    price_raw = round(random.uniform(50000, 800000), 2)
    price_roll = random.random()
    if price_roll < 0.06:
        price_str = ""
    elif price_roll < 0.14:
        price_str = "${:,.2f}".format(price_raw)
    elif price_roll < 0.20:
        price_str = "{:,.2f}".format(price_raw)
    elif price_roll < 0.25:
        price_str = "{:.2e}".format(price_raw)
    elif price_roll < 0.28:
        price_str = "$ {:,.2f}".format(price_raw)
    else:
        price_str = str(price_raw)

    cat = random.choice(categories)
    if random.random() < 0.15:
        cat = cat.upper()
    if random.random() < 0.08:
        cat = " {} ".format(cat)
    if random.random() < 0.05:
        cat = ""

    zipcode = str(random.randint(10000, 99999))
    if random.random() < 0.10:
        zipcode = "{}-{}".format(zipcode[:3], zipcode[3:])
    if random.random() < 0.05:
        zipcode = " {}".format(zipcode)

    rows.append({
        "sqft": sqft_str,
        "bedrooms": bedrooms,
        "age": age_str,
        "price": price_str,
        "category": cat,
        "zipcode": zipcode,
    })

dup_count = 0
for i in range(30):
    src_idx = random.randint(0, min(239, 240 - 1))
    src = dict(rows[src_idx])
    rows.append(src)
    dup_count += 1

for i in range(30):
    src_idx = random.randint(0, 239)
    src = rows[src_idx]
    sqft_val = src['sqft'].replace('$', '').replace(',', '').strip()
    try:
        sqft_num = float(sqft_val)
        new_sqft = "${:,.1f}".format(sqft_num)
    except Exception:
        new_sqft = src['sqft']
    new_row = dict(src)
    new_row['sqft'] = new_sqft
    rows.append(new_row)

random.shuffle(rows)

os.makedirs("/app/data", exist_ok=True)
with open("/app/data/housing.csv", "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=["sqft", "bedrooms", "age", "price", "category", "zipcode"], quoting=csv.QUOTE_MINIMAL)
    writer.writeheader()
    for row in rows:
        writer.writerow(row)

print("Dataset generated")
PYEOF
echo "Setup complete"
