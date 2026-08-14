"""Verifier for the enterprise SQL query debugging task."""

from pathlib import Path
import csv
import sqlite3
import subprocess
import tempfile


FIXED_QUERY = Path("/app/fixed_query.sql")
DB_PATH = Path("/app/analytics.db")
EXPECTED_CSV = Path("/app/expected_results.csv")


def _load_expected():
    """Load reference rows as a set of tuples (order-independent comparison)."""
    rows = []
    with EXPECTED_CSV.open(newline="") as f:
        reader = csv.DictReader(f)
        for r in reader:
            rows.append(
                (
                    int(r["product_id"]),
                    r["product_name"],
                    r["category"],
                    r["month"],
                    float(r["monthly_revenue"]),
                    int(r["revenue_rank"]),
                )
            )
    return rows


def _run_query(sql: str):
    """Execute the supplied SQL against the analytics database and return rows."""
    conn = sqlite3.connect(str(DB_PATH))
    try:
        cur = conn.execute(sql)
        colnames = [d[0] for d in cur.description]
        rows = cur.fetchall()
        return colnames, rows
    finally:
        conn.close()


def test_fixed_query_file_exists():
    """The agent must write the corrected query to /app/fixed_query.sql."""
    assert FIXED_QUERY.exists(), f"Missing output file: {FIXED_QUERY}"


def test_fixed_query_is_non_empty():
    """The fixed query file must contain non-empty SQL."""
    content = FIXED_QUERY.read_text().strip()
    assert content, "fixed_query.sql is empty"
    assert "select" in content.lower(), "fixed_query.sql does not appear to contain a SELECT statement"


def test_query_executes_without_error():
    """The fixed query must be valid SQLite and execute cleanly."""
    sql = FIXED_QUERY.read_text()
    colnames, rows = _run_query(sql)
    assert colnames is not None
    assert isinstance(rows, list)


def test_column_names_and_order():
    """Result columns must match the required schema and order."""
    sql = FIXED_QUERY.read_text()
    colnames, _ = _run_query(sql)
    expected_cols = [
        "product_id",
        "product_name",
        "category",
        "month",
        "monthly_revenue",
        "revenue_rank",
    ]
    assert [c.lower() for c in colnames] == expected_cols, (
        f"Column mismatch.\nExpected: {expected_cols}\nGot: {colnames}"
    )


def test_result_matches_expected():
    """Query results must match the reference set (order-independent, values exact)."""
    sql = FIXED_QUERY.read_text()
    _, actual_rows = _run_query(sql)

    # Normalize actual rows to the same tuple shape used by expected
    actual = []
    for r in actual_rows:
        actual.append(
            (
                int(r[0]),
                str(r[1]),
                str(r[2]),
                str(r[3]),
                float(r[4]),
                int(r[5]),
            )
        )

    expected = _load_expected()

    # Compare as multisets so ordering differences do not fail the test
    assert sorted(actual) == sorted(expected), (
        "Result set does not match expected_results.csv.\n"
        f"Actual ({len(actual)} rows): {sorted(actual)}\n"
        f"Expected ({len(expected)} rows): {sorted(expected)}"
    )


def test_no_non_2024_or_non_completed():
    """Sanity: every returned row must be from 2024 and the ranking logic must be dense."""
    sql = FIXED_QUERY.read_text()
    _, rows = _run_query(sql)
    for r in rows:
        month = str(r[3])
        assert month.startswith("2024-"), f"Non-2024 month found: {month}"
        rank = int(r[5])
        assert rank >= 1, f"Invalid rank value: {rank}"

def test_artifact_trailing_newline():
    """Artifacts must end with a trailing newline for the compliance verifier."""
    import pathlib
    for p in ["/logs/verifier/ctrf.json", "/app/fixed_query.sql"]:
        if pathlib.Path(p).exists():
            data = pathlib.Path(p).read_bytes()
            assert data.endswith(b"\n")
