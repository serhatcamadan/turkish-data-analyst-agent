"""Sanity checks on data/su.duckdb."""

from pathlib import Path

import duckdb

DB_PATH = Path(__file__).parent / "su.duckdb"
TABLES = ["tuketim", "abone", "tarife", "uretim"]

con = duckdb.connect(str(DB_PATH), read_only=True)


def show(title: str, sql: str) -> None:
    print(f"\n--- {title}")
    for row in con.execute(sql).fetchall():
        print("  " + " | ".join(str(value) for value in row))


show(
    "districts (in tuketim | in abone | only in one of them)",
    "WITH t AS (SELECT DISTINCT ilce FROM tuketim), a AS (SELECT DISTINCT ilce FROM abone) "
    "SELECT (SELECT count(*) FROM t), (SELECT count(*) FROM a), "
    "(SELECT count(*) FROM t FULL JOIN a USING (ilce) "
    "WHERE t.ilce IS NULL OR a.ilce IS NULL)",
)
for table in ("tuketim", "abone", "uretim"):
    show(
        f"{table}: first year | last year",
        f"SELECT min(yil), max(yil) FROM {table}",
    )
for table in ("tuketim", "uretim"):
    show(
        f"{table}: months in the last year",
        f"SELECT count(DISTINCT ay) FROM {table} WHERE yil = (SELECT max(yil) FROM {table})",
    )

for table in TABLES:
    columns = [row[0] for row in con.execute(f"DESCRIBE {table}").fetchall()]
    nulls = ", ".join(f"count(*) - count({column})" for column in columns)
    counts = con.execute(f"SELECT {nulls} FROM {table}").fetchone()
    empty = {column: n for column, n in zip(columns, counts) if n}
    duplicates = con.execute(
        f"SELECT (SELECT count(*) FROM {table}) - "
        f"(SELECT count(*) FROM (SELECT DISTINCT * FROM {table}))"
    ).fetchone()[0]
    print(f"\n--- {table}: empty values {empty or 'none'}, duplicate rows {duplicates:,}")

show(
    "negative values (tuketim | abone | tarife | uretim)",
    "SELECT (SELECT count(*) FROM tuketim WHERE abone_adedi < 0 OR toplam_tuketim_m3 < 0), "
    "(SELECT count(*) FROM abone WHERE abone_sayisi < 0), "
    "(SELECT count(*) FROM tarife WHERE su_fiyati < 0 OR atiksu_fiyati < 0), "
    "(SELECT count(*) FROM uretim WHERE uretim_m3 < 0)",
)
show(
    "join on district and year, both sides summed first "
    "(joined rows | distinct keys | subscribers after join | subscribers in abone)",
    "WITH t AS (SELECT ilce, yil, sum(toplam_tuketim_m3) AS m3 FROM tuketim "
    "WHERE abonelik_turu = 'Su' GROUP BY ALL), "
    "a AS (SELECT ilce, yil, sum(abone_sayisi) AS n FROM abone GROUP BY ALL), "
    "j AS (SELECT * FROM t JOIN a USING (ilce, yil)) "
    "SELECT count(*), count(DISTINCT (ilce, yil)), sum(n), "
    "(SELECT sum(abone_sayisi) FROM abone WHERE yil BETWEEN 2014 AND 2023) FROM j",
)
