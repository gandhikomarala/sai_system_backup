# ML Housing Price Regression

## Task Description

Preprocess a messy housing dataset, engineer features, train a Ridge regression model, and compute evaluation metrics.

## Difficulty Rationale

This task requires careful data cleaning with multiple formatting traps (currency symbols, scientific notation, embedded whitespace), feature engineering, proper train/test split, and scikit-learn Pipeline construction.

## Verification Approach

The verifier checks that:
- Data is cleaned correctly (whitespace, duplicates, column parsing)
- Features are engineered as specified (log_sqft, sqft_bedroom)
- Model is trained with correct Pipeline (StandardScaler + Ridge)
- Metrics are computed with exact precision
- Output files have correct format and trailing newlines

## Solution Approach

The solution loads the data, applies cleaning steps, engineers features, splits data deterministically, trains the model, and outputs metrics and predictions.
