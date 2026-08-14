The file `/app/data/dataset.csv` has 20 emails with such columns: sender, subject, body, category. First, clean the data (remove whitespaces, delete rows with empty senders, delete duplicates with the same sender + subject, replace invalid categories with social). Second, learn a TF‑IDF + LogisticRegression classifier from this data (use scikit‑learn). Third, calculate the same metrics as in the reference `/app/reference/expected_output.json` and save them as a JSON file to `/app/output/metrics.json`.

Write a Python script `/app/run.py` that will take the data file, clean it, split it into training and test sets, train the model, make predictions, calculate metrics, and save the results. The script should follow these steps:

Read the data from `/app/data/dataset.csv`.
Clean the data according to the rules above.
Split the data into training and test sets (use the first 80% of data as training).
Train a model with a  `TfidfVectorizer(max_features=50)` and `LogisticRegression(C=1.0)`.
Calculate `accuracy`, `precision_macro`, `recall_macro`, `f1_macro`, `confusion_matrix` for the model.
Save the metrics as a JSON file to `metrics.json` in `/app/output/`.
Save the predicted labels as a CSV file to `predictions.csv` in `/app/output/` .

Use absolute paths for all operations. The reference output with the required metrics is stored in `/app/reference/expected_output.json`.

# Data Cleaning Rules (to be inferred from raw data)

Before building the model, you must clean the data according to the original preprocessing rules. Examine the sample files in `/app/data/sample/` to identify the transformations previously applied. The cleaning steps are:

1. Properly handle CSV parsing issues, especially quoted fields that contain internal delimiters.
2. Exclude any rows where the sender field is empty after removing whitespace.
3. For entries with missing or invalid category values (i.e., not one of spam, promo, social), infer the correct category based on the sender’s domain.
4. Eliminate duplicate entries using a composite key of sender and subject, both stripped of whitespace; keep only the first occurrence for each unique key.

# Model Development

Develop a classification pipeline that processes the subject and body text fields in a way that aligns with the reference implementation. You’ll need to reverse-engineer the necessary parameters by analyzing the reference output and comparing it with your cleaned data. Then, build a model using only scikit-learn components that replicates the text-processing behavior observed.

# Evaluation Metrics

After cleaning and splitting the data—using the first 80% for training and the last 20% for testing—compute the following metrics on the test set. Round all floating-point results to four decimal places.
Required metrics:
- `accuracy`: Overall classification accuracy
- `precision_macro`: Precision averaged uniformly across classes
- `recall_macro`: Recall averaged uniformly across classes
- `f1_macro`: F1-score averaged uniformly across classes
- `precision_weighted`: Precision averaged by class frequency
- `recall_weighted`: Recall averaged by class frequency
- `f1_weighted`: F1-score averaged by class frequency
- `true_positives`: Sum of correct predictions (diagonal elements in confusion matrix)
- `false_positives`: Sum of incorrect positive predictions per column (off-diagonal)
- `false_negatives`: Sum of missed predictions per row (off-diagonal)
- `total_train`: Number of training samples after cleaning
- `total_test`: Number of test samples
- `confusion_matrix`: A 3x3 matrix (as a list of lists) showing predicted vs. actual labels
# Output Files
File 1: `/app/output/metrics.json`
Generate a JSON file containing all the above metrics, formatted with an indent of 2 spaces. Include a trailing newline. All float values must be rounded to four decimal places, and the confusion matrix should be included as a nested list.
File 2: `/app/output/predictions.csv`
Produce a CSV file with two columns: sender and predicted_category. It should include one row per test sample, sorted alphabetically by sender, and end with a newline.
# Key Constraints
- All data cleaning logic must be deduced from the sample files in `/app/data/sample/`.
- Final metric values must exactly match the reference output within acceptable rounding limits.
- The pipeline must handle input files up to 5GB without failure.
- Training must use the first 80% of cleaned data; testing uses the remaining 20%.

You may consult the reference implementation in `/app/reference/` to verify your approach, but you must implement your own clean, standalone version.
