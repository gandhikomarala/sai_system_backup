import struct
import zlib
import os
import polars as pl

RECORD_BEGIN = 1
RECORD_DATA = 2
RECORD_COMMIT = 3
RECORD_ABORT = 4

def encode_record(tx_id: int, rec_type: int, payload: bytes = b"") -> bytes:
    header_body = struct.pack(">IB", tx_id, rec_type) + payload
    crc = zlib.crc32(header_body) & 0xFFFFFFFF
    length = len(header_body)
    return struct.pack(">II", length, crc) + header_body

def encode_data_record(tx_id: int, key: str, val: str) -> bytes:
    key_bytes = key.encode("utf-8")
    val_bytes = val.encode("utf-8")
    payload = struct.pack(">H", len(key_bytes)) + key_bytes + val_bytes
    return encode_record(tx_id, RECORD_DATA, payload)

def create_fixture():
    app_dir = os.path.abspath(os.path.dirname(__file__))
    fixture_dir = os.path.join(app_dir, "fixtures/store_crash_fixture")
    os.makedirs(fixture_dir, exist_ok=True)
    
    wal_path = os.path.join(fixture_dir, "wal_001.log")
    index_path = os.path.join(fixture_dir, "index.parquet")
    
    records = []
    
    # Tx 101: Committed
    records.append(encode_record(101, RECORD_BEGIN))
    records.append(encode_data_record(101, "order_1001", '{"user": "alice", "total": 49.99}'))
    records.append(encode_data_record(101, "order_1002", '{"user": "bob", "total": 12.50}'))
    records.append(encode_record(101, RECORD_COMMIT))
    
    # Tx 102: Committed
    records.append(encode_record(102, RECORD_BEGIN))
    records.append(encode_data_record(102, "order_1003", '{"user": "charlie", "total": 89.00}'))
    records.append(encode_record(102, RECORD_COMMIT))
    
    # Tx 103: Uncommitted + Torn Write
    records.append(encode_record(103, RECORD_BEGIN))
    records.append(encode_data_record(103, "order_1004", '{"user": "david", "total": 5.00}'))
    
    raw_wal = b"".join(records) + b"\x00\x00\x08\xDEAD\xBEEF\x12\x34"  # Corrupt trailing bytes
    
    with open(wal_path, "wb") as f:
        f.write(raw_wal)
        
    # Write stale/corrupt index
    stale_df = pl.DataFrame({
        "key": ["order_9999"],
        "tx_id": [pl.Series([9999], dtype=pl.UInt32)],
        "val": ['{"user": "ghost"}'],
        "offset": [pl.Series([0], dtype=pl.UInt64)]
    })
    stale_df.write_parquet(index_path)
    
    print("Crash fixture generated successfully at", fixture_dir)

if __name__ == "__main__":
    create_fixture()
