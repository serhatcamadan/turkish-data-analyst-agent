"""Build a small made-up database with the same schema as su.duckdb.

The rows go through the same SQL as the real build, so the schema cannot drift.
They contain the traps of the real data: wastewater rows, identical subscriber
rows, a partial last year, an impossible value and a repeated production row.
"""

from pathlib import Path

import duckdb

from data.build_db import TABLES

SAMPLE_PATH = Path(__file__).parent / "sample.duckdb"

DISTRICTS = ["KARŞIYAKA", "ALİAĞA", "KONAK", "ÇİĞLİ"]
MONTHS = {2022: 12, 2023: 12, 2024: 9}


def raw_rows() -> dict[str, tuple[list[str], list[tuple]]]:
    periods = [(year, month) for year, months in MONTHS.items() for month in range(1, months + 1)]

    consumption = [
        (year, month, district, "ATATÜRK", "Konut", kind, "KONUT", 10 + i, 100 * (i + 1) + month)
        for year, month in periods
        for i, district in enumerate(DISTRICTS)
        for kind in ("Su", "Atıksu")
    ]
    consumption.append((2023, 1, "KONAK", "ATATÜRK", "Konut Dışı", "Atıksu", "KUYU", 1, 5e28))

    subscribers = [
        (year, "KONUT", district, 50 + i)
        for year in (2022, 2023)
        for i, district in enumerate(DISTRICTS)
        for _ in range(2)
    ]

    tariffs = [
        (band, price, "KONUT  ABONELERİ", 0, "SU", "7/1/2024 12:00:00 AM")
        for band, price in [("   0-  13 m3", 20), ("  13-  20 m3", 30), ("  20-üstü m3", 45)]
    ]

    production = [
        (year, month, source, 1000 * month)
        for year, month in periods
        for source in ("Tahtalı Barajı", "Göksu Kuyuları")
    ]
    production.append(production[0])

    return {
        "tuketim": (
            ["YIL", "AY", "ILCE", "MAHALLE", "ABONELIK_GRUBU", "ABONELIK_TURU",
             "ABONE_TIPI", "ABONE_ADEDI", "ORTALAMA_TUKETIM"],
            consumption,
        ),
        "abone": (["YIL", "ABONE_TIPI_ADI", "ILCE_ADI", "ABONE_SAYISI"], subscribers),
        "tarife": (
            ["BARAJ_METRE_KUP", "SU_FIYATI", "ABONE_TIPI", "ATIKSU_FIYATI", "TUR",
             "GECERLILIK_TARIHI"],
            tariffs,
        ),
        "uretim": (["YIL", "AY", "URETIM_KAYNAGI", "URETIM_MIKTARI"], production),
    }


def build_sample_db(path: Path = SAMPLE_PATH) -> Path:
    path.unlink(missing_ok=True)
    con = duckdb.connect(str(path))
    for table, (columns, rows) in raw_rows().items():
        definition = ", ".join(f"{column} VARCHAR" for column in columns)
        con.execute(f"CREATE TEMP TABLE raw_{table} ({definition})")
        placeholders = ", ".join("?" for _ in columns)
        con.executemany(
            f"INSERT INTO raw_{table} VALUES ({placeholders})",
            [[str(value) for value in row] for row in rows],
        )
        con.execute(f"CREATE TABLE {table} AS {TABLES[table]} ORDER BY ALL")
    con.close()
    return path


if __name__ == "__main__":
    con = duckdb.connect(str(build_sample_db()), read_only=True)
    for table in TABLES:
        print(table, con.execute(f"SELECT count(*) FROM {table}").fetchone()[0])
