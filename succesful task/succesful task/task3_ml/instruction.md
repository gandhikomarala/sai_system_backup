You get a messy housing dataset at `/app/data/housing.csv`. Columns: `sqft`, `bedrooms`, `age`, `price`, `category`, `zipcode`. The data has formatting traps — currency symbols, commas, scientific notation, embedded whitespace. Handle them carefully.

## Data Preparation

Strip whitespace from every string column in every row. Remove duplicates based on the columns `sqft`, `bedrooms`, and `age` — two rows sharing the same values in all three are duplicates. Among duplicates, keep the row with the highest `price`. If there is still a tie, keep the first occurrence.

## Column Parsing

- **sqft**: Remove any `$` and `,`, parse as float. Some values use scientific notation (e.g. `1.23e+03`). Unparseable values are missing — fill with the column MEAN of non-missing values.
- **bedrooms**: Integer, no cleaning.
- **age**: Remove suffix text like ` years old`, ` years`. Then convert to float. Missing values must be filled with `0`.
- **price**: Remove `$`, `,`, strip surrounding whitespace, parse as float. Some values have a space between `$` and digits, or use scientific notation. Unparseable values are missing — fill with the MEAN of non-missing prices.
- **category**, **zipcode**: Strip whitespace, no further cleaning needed. These columns are identifiers, not model features.

## Feature Engineering

After all columns are clean and before the split, create two extra features:
- `log_sqft` = natural log of sqft (use `math.log` — sqft is always positive)
- `sqft_bedroom` = sqft multiplied by bedrooms

Select `sqft`, `bedrooms`, `age`, `log_sqft`, and `sqft_bedroom` as model features. Do NOT include `category` or `zipcode` in the feature matrix.

## Train / Test Split

Split the data randomly using seed `42`. Use 80 % of rows for training, the rest for testing.

## Model

Build a scikit-learn `Pipeline` with exactly these stages in order:
1. `StandardScaler` with defaults
2. `Ridge` regression with `alpha=1.0` and `random_state=42`

Fit on the training set only. The scaler must not see test data.

## Metrics

Predict on the test set and compute (all rounded to 4 decimal places):
- `rmse` — `math.sqrt(mean_squared_error(...))`
- `mae` — mean absolute error
- `r2` — R-squared
- `total_train` — number of training rows
- `total_test` — number of test rows
- `total_samples` — valid rows after dedup

## Outputs

**`/app/output/metrics.json`**: JSON object with the six keys above, pretty-printed with `indent=2`, ending with a trailing newline. Floats rounded to exactly 4 decimal places.

**`/app/output/predictions.csv`**: CSV with header `zipcode,predicted_price`. One row per test sample, sorted by `zipcode` ascending (string sort). Prices formatted with exactly 2 decimal places. Must end with a trailing newline. Only test-set samples.
