import os
import polars as pl

class IndexManager:
    def __init__(self, index_path: str):
        self.index_path = index_path

    def rebuild(self, records):
        if not records:
            df = pl.DataFrame(schema={
                "key": pl.Utf8,
                "tx_id": pl.UInt32,
                "val": pl.Utf8,
                "offset": pl.UInt64
            })
        else:
            keys = [r["key"] for r in records]
            tx_ids = [r["tx_id"] for r in records]
            vals = [r["val"] for r in records]
            offsets = [r["offset"] for r in records]

            df = pl.DataFrame({
                "key": pl.Series(keys, dtype=pl.Utf8),
                "tx_id": pl.Series(tx_ids, dtype=pl.UInt32),
                "val": pl.Series(vals, dtype=pl.Utf8),
                "offset": pl.Series(offsets, dtype=pl.UInt64)
            }).sort(["key", "offset"])

        os.makedirs(os.path.dirname(os.path.abspath(self.index_path)), exist_ok=True)
        df.write_parquet(self.index_path)
