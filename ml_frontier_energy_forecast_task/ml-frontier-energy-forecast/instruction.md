We have an hourly energy dataset sitting at `/app/data/energy.csv`. Each row contains `building_id`, `timestamp_raw`, `temperature_raw`, `humidity_raw`, `occupancy_raw`, and `consumption_raw`. Unfortunately, it's been bounced between a few export tools and the formatting is all over the place — same measurements showing up in different units, numbers with random suffixes and separators, and plenty of blank cells. Your job is to clean it up so a forecast model can actually be trained on it, then write the results to `/app/output`.

Here's what the raw values look like and how to handle them:
 `timestamp_raw` comes in several flavors: epoch seconds, ISO-8601 with a trailing `Z`, `YYYY-MM-DD HH:MM:SS`, `DD/MM/YYYY HH:MM`, or `Mon DD, YYYY HH:MM`. They all represent the same instant in time, so normalize everything to a UTC epoch. If a row's timestamp can't be parsed, drop it.
 `temperature_raw` is Celsius unless it has an `F` suffix — then it's Fahrenheit and you need to convert using `(F - 32) × 5/9`. A `C` suffix or a comma as a decimal separator still means Celsius, and no suffix at all is also Celsius.
 `humidity_raw` is a value between 0 and 1. If it comes with a `%` or `pct` suffix, divide by 100. A comma as the decimal separator is just a regular decimal. And if the value is above 1.0, treat it as a percentage regardless of how it's formatted.
 `occupancy_raw` is a count, sometimes followed by a `people` suffix. If it's missing, treat it as 0.
 `consumption_raw` is the target we're trying to forecast. It might have a `kWh` suffix, apostrophe or comma as thousands separators, European-style decimals (dot for thousands, comma for the decimal), or even scientific notation. When both a comma and a dot show up, the right-most one is the decimal. A lone comma is also the decimal. Any row where consumption can't be parsed gets dropped entirely — we never impute the target.
 Treat the following as missing: `N/A`, `NA`, `null`, `-`, `missing`, `NaN`, `unknown`, and empty strings.
 If multiple readings share the same `building_id` and timestamp, keep the first one and discard the rest.
 For missing temperatures and humidities, fill them in with the median of that building's non-missing values. Compute these medians before doing any imputation.
For modeling:
 Sort the cleaned rows by timestamp in ascending order. The first 80% of the data becomes the training set; the remaining 20% is the test set.
 Features must be created in this exact order: sine and cosine of the hour (period 24), sine and cosine of the weekday (Monday = 0, period 7), a weekend flag (1 on Saturday or Sunday, 0 otherwise), sine and cosine of the month (January = 1, period 12), `temperature_c`, `humidity`, `occupancy`, and a numeric encoding of the building code (`B001` = 0 through `B005` = 4).
 Fit a `RandomForestRegressor` with `n_estimators=250`, `max_depth=10`, `min_samples_leaf=2`, `random_state=42`, `n_jobs=1`.
 The predictions are the model's regression outputs on the test set.
The test reads from these paths:

- `/app/output/metrics.json`: keys `rmse`, `mae`, `r2` (each rounded to 4 decimal places), `total_train`, `total_test`, `total_rows` (rows left after dropping and deduplication), `duplicates_removed`, `dropped_target`, `imputed_temp`, `imputed_humidity`. The file ends with a trailing newline.

- `/app/output/predictions.csv`: header `epoch,building_id,predicted_consumption`, one row per test row, `predicted_consumption` to exactly 2 decimal places, rows sorted by `epoch` then `building_id` ascending. The file ends with a trailing newline.
