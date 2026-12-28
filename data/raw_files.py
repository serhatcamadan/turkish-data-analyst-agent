"""Load the raw CSV files into DuckDB as text."""

from pathlib import Path

import duckdb

RAW_DIR = Path(__file__).parent / "raw"
FILES = {
    "tuketim": "izsu-yillik-ilce-mahalle-su-tuketimi.csv",
    "abone": "yillik-ilce-abone-sayilari.csv",
    "tarife": "su-atiksu-tarifeleri.csv",
    "uretim": "izsu-su-uretiminin-aylara-ve-kaynaklara-gore-dagilimi.csv",
}


def load() -> duckdb.DuckDBPyConnection:
    """Load every raw file into an in-memory table named raw_<table>."""
    con = duckdb.connect()
    for table, filename in FILES.items():
        relation = con.read_csv(str(RAW_DIR / filename), sep=";", header=True, all_varchar=True)
        relation.create(f"raw_{table}")
    return con
