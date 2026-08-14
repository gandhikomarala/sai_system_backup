ML Classification: Legacy Inference Evaluation

We have a situation. The old GPU cluster was decommissioned last week and the archive extraction produced two things: a dump of the model checkpoint files in /app/puzzle/ and an inference log at /app/data/transactions.log. The migration vendor told us everything was clean but our spot checks say otherwise. We need you to go through these exports, clean them up, and produce the compliance deliverables.

The puzzle directory has files from various training checkpoints. Our engineers confirm the weight values are in there but the filenames got mangled during transfer. Some files have names with spaces, dollar signs, semicolons, brackets, dashes at the start that look like flags, quotes, multiple dots — the whole zoo. There are also symlinks that the transfer tool created for some reason; those don't contain actual weights. You'll need to traverse the whole tree including subdirectories a, b, c/d, and any others.

Each regular file contains one weight value. The vendor's export tool encoded numbers in different formats depending on which node they came from: hex values have 0x or 0X, binary has 0b or 0B, some use the old Unix octal with just a leading zero, others use Python octal with 0o or 0O, and plain decimal obviously has no prefix. You'll need to detect and parse all of these correctly. Strip whitespace from the file contents first since some have padding. Empty files or files with garbage like "not a number" should count as zero.

Add up all the weight values from regular files and write the total to /app/key.txt. That's the model fingerprint and we'll need it for the compliance report.

Now, the transactions.log is supposed to be the inference results from the last model evaluation run. The vendor set up the export with pipe delimiters but the data itself is messy. Each line has the format ID, timestamp, score, true label, and description separated by pipes. The true label is always either "purchase" or "refund" depending on what actually happened with each transaction.

The score field is particularly problematic. The legacy system used European locale settings so amounts come in several confusing variations. Some use a comma where a decimal point should be, like 250,50 meaning 250.50. Some use dots as thousands separators with a comma as decimal, like 1.234,56 meaning 1234.56. And we've seen cases with multiple dots like 1.234.567,89 meaning 1234567.89. Every score in the final output needs to use standard decimal format with exactly two decimal places using half-up rounding.

There are other issues too. Some descriptions contain non-breaking space characters that aren't normal spaces — replace those with regular spaces. Some IDs appear multiple times because the export ran overlapping windows; in those cases keep only the last occurrence in file order. Some descriptions contain pipe characters that shouldn't be treated as delimiters since the format only uses the first four pipes as column separators. And every field has inconsistent whitespace that needs trimming.

After you have cleaned all the records, the next step is to evaluate the model. The model fingerprint from the first task tells you the decision boundary. Compare each record's score against the threshold derived from the fingerprint to determine the predicted label. Records are classified as purchases or refunds depending on whether the score is at or above the threshold or below it. Count how many predictions match or differ from the actual labels, broken down by the usual four categories — true and false positives and negatives — with purchase being the positive class.

From those counts compute the standard classification metrics: accuracy, precision, recall, and the F1 score.

Everything needs to go into two files under /app/output/:

1. `/app/output/predictions.csv` — CSV with header row of id,score,predicted_label,true_label followed by one row per unique record with comma-separated values.
2. `/app/output/metrics.json` — JSON containing the computed metrics as numbers with exactly two decimal places: accuracy, precision, recall, f1, the threshold you used, and the total number of unique records.

Both files absolutely must end with a trailing newline character or the compliance verifier will reject them. Same goes for `/app/key.txt` — it needs a trailing newline too.

Also make sure to clean up after yourself — the solution code, test files, and environment setup should not be present in the final output.
