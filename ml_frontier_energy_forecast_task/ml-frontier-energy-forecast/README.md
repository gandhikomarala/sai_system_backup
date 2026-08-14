# ML Frontier — Energy Forecast

A Terminus 3 (Terminal-Bench 3.0) frontier-tier task: clean a messy hourly energy dataset and train a deterministic random-forest forecast model, producing exact-format artifacts.

## Overview

An hourly energy dataset is provided at `/app/data/energy.csv`, one reading per row, with columns `building_id`, `timestamp_raw`, `temperature_raw`, `humidity_raw`, `occupancy_raw`, and `consumption_raw`. The values are intentionally messy — mixed units, stray suffixes, European-style decimals, multiple timestamp formats, missing cells, and duplicate readings. The agent must clean the data, impute per-building medians, train a documented random forest, and write exact-format results to `/app/output`.

The task rewards careful, exact parsing: silent unit signals, row-level drops versus imputation, and metrics that must match a pinned implementation to four decimal places.

## Inputs & Outputs

- **Input:** `/app/data/energy.csv` (generated at container build by `environment/setup.sh`)
- **Outputs:**
  - `/app/output/metrics.json` — `rmse`, `mae`, `r2` (4 decimal places) plus row counts and cleanup tallies; ends with a trailing newline
  - `/app/output/predictions.csv` — header `epoch,building_id,predicted_consumption`, one row per test row, `predicted_consumption` to exactly 2 decimals, sorted by `epoch` then `building_id`; ends with a trailing newline

## Task Components

| Component | Path | Notes |
|---|---|---|
| Task manifest | `task.toml` | Category `ML`, subcategory `Training`, difficulty `frontier` |
| Instructions | `instruction.md` | Human-written prose, absolute `/app/` paths |
| Environment | `environment/` | `Dockerfile` (digest-pinned), `.dockerignore`, `setup.sh`, `requirements.txt` |
| Oracle solution | `solution/solve.sh` | Deterministic reference implementation |
| Verifier | `tests/` | `Dockerfile`, `test.sh`, `test_outputs.py` (21 pytest assertions) |

## Difficulty

Tier: **frontier**. The Fahrenheit/percentage/unit parsing is silently signalled by suffixes only, target rows must be dropped rather than imputed, and the random-forest metrics must match exactly to 4 decimal places — easy to get wrong, hard to notice.

## Solution Approach

1. Parse the five timestamp formats to UTC epoch; drop rows whose timestamp will not parse.
2. Convert Fahrenheit and percentage humidity to Celsius and fractions; normalize comma/dot decimals and thousands separators.
3. Drop rows with unparseable consumption (the target is never imputed) and duplicate readings (keep the first occurrence).
4. Impute missing temperatures and humidities with per-building medians, computed before any imputation.
5. Sort by timestamp; the first 80% are training, the rest are test.
6. Build the documented feature vector, fit a `RandomForestRegressor` (`n_estimators=250`, `max_depth=10`, `min_samples_leaf=2`, `random_state=42`, `n_jobs=1`), and write the exact-format artifacts.

## Verification

An exact-value harness runs a random forest under a pinned scikit-learn version and asserts every metric and row count to 4 decimal places, plus file formats and trailing newlines. The verifier runs in a separate container the agent cannot reach.

## Relevant Experience

Comfort with pandas parsing (strftime maps, comma/dot decimals), per-group imputation, `sklearn.RandomForestRegressor`, and writing exact, newline-terminated artifacts.

## Metadata

- **Author:** T.Tejaswar (`ttejaswar1234@gmail.com`)
- **Tags:** `machine-learning`, `forecasting`, `unit-conversion`, `imputation`, `random-forest`
- **Languages:** `bash`, `python`
- **Expert time estimate:** 8 hours
- **Agent timeout:** 5400s · **Verifier timeout:** 1800s · **Network:** no-network
