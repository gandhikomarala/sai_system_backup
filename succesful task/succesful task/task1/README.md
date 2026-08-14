# ML Classification: Legacy Inference Evaluation

## Task Description

Clean up messy model checkpoint files and an inference log, compute a model fingerprint, and produce classification metrics.

## Difficulty Rationale

This task requires handling multiple number formats (hex, binary, octal, decimal), cleaning pipe-delimited data with edge cases, and computing standard classification metrics.

## Verification Approach

The verifier checks that:
- All weight values are correctly parsed and summed
- Transaction records are properly cleaned and deduplicated
- Classification metrics are computed correctly
- Output files have correct format and trailing newlines

## Solution Approach

The solution parses various number formats, cleans the transaction data, computes the threshold from the fingerprint, and generates predictions with metrics.
