# ML Model Evaluation Pipeline

## Task Description

Preprocess a messy customer churn dataset, train a LogisticRegression classifier, and compute evaluation metrics.

## Difficulty Rationale

This task requires careful data preprocessing with specific ordering requirements, deterministic train/test split, and precise metric computation.

## Verification Approach

The verifier checks that:
- Data is cleaned correctly (whitespace, duplicates, score column)
- Train/test split is deterministic
- Model is trained with specified parameters
- Metrics are computed with exact precision

## Solution Approach

The solution loads the data, applies cleaning steps in order, trains the model, and outputs metrics and predictions.
