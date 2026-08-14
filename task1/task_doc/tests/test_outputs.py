import os
import shutil
import subprocess
import sys

import polars as pl
import pytest


def get_app_dir():
    if os.path.exists("/app"):
        return "/app"
    if os.path.exists("eventstore"):
        return os.path.abspath(".")
    return os.path.abspath("environment/app")


APP_DIR = get_app_dir()
sys.path.insert(0, APP_DIR)

FIXTURE_DIR = os.path.join(APP_DIR, "fixtures/store_crash_fixture")


@pytest.fixture
def temp_store(tmp_path):
    """Fixture that copies the crashed store directory into a temp location for repair tests."""
    target_dir = str(tmp_path / "store")
    shutil.copytree(FIXTURE_DIR, target_dir)
    return target_dir


def test_eventstore_cli_repair_execution(temp_store):
    """Verify that running the eventstore CLI repair command succeeds cleanly."""
    res = subprocess.run([sys.executable, "-m", "eventstore.cli", "repair", temp_store], capture_output=True, text=True, check=False, cwd=APP_DIR)
    assert res.returncode == 0, f"Repair CLI failed with stderr: {res.stderr}"


def test_polars_index_schema_and_contents(temp_store):
    """Verify that rebuilt index.parquet contains exact committed keys and excludes uncommitted/torn records."""
    subprocess.run([sys.executable, "-m", "eventstore.cli", "repair", temp_store], check=True, cwd=APP_DIR)

    index_path = os.path.join(temp_store, "index.parquet")
    assert os.path.exists(index_path), f"Index file missing at {index_path}"

    df = pl.read_parquet(index_path)

    # Check schema
    assert "key" in df.columns
    assert "tx_id" in df.columns
    assert "val" in df.columns
    assert "offset" in df.columns

    keys = df["key"].to_list()
    assert keys == ["order_1001", "order_1002", "order_1003"], f"Unexpected index keys: {keys}"

    # Verify order_1004 (uncommitted/torn) and order_9999 (stale ghost) are absent
    assert "order_1004" not in keys
    assert "order_9999" not in keys


def test_wal_file_truncation(temp_store):
    """Verify that the binary WAL log file is truncated at the last committed transaction record."""
    wal_path = os.path.join(temp_store, "wal_001.log")
    initial_size = os.path.getsize(wal_path)

    subprocess.run([sys.executable, "-m", "eventstore.cli", "repair", temp_store], check=True, cwd=APP_DIR)

    repaired_size = os.path.getsize(wal_path)
    assert repaired_size < initial_size, f"WAL file was not truncated: initial {initial_size}, repaired {repaired_size}"
