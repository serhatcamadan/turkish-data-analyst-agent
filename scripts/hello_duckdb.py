"""Check that DuckDB runs: an in-memory SELECT 42."""

import duckdb

print(duckdb.connect().execute("SELECT 42").fetchone()[0])
