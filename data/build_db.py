"""Build data/su.duckdb from the raw files. The same input gives the same tables."""

from pathlib import Path

from data.raw_files import FILES, load

DB_PATH = Path(__file__).parent / "su.duckdb"

# Monthly consumption at or above this is physically impossible (the city produces
# about 0.02 billion m³ a month), so the value is dropped but the row is kept.
IMPOSSIBLE_M3 = 1e9


def clean(column: str) -> str:
    """Trim a text column and collapse repeated spaces."""
    return f"trim(regexp_replace({column}, '\\s+', ' ', 'g'))"


TABLES = {
    "tuketim": f"""
        SELECT YIL::INTEGER AS yil,
               AY::INTEGER AS ay,
               {clean("ILCE")} AS ilce,
               {clean("MAHALLE")} AS mahalle,
               {clean("ABONELIK_GRUBU")} AS abonelik_grubu,
               {clean("ABONELIK_TURU")} AS abonelik_turu,
               {clean("ABONE_TIPI")} AS abone_tipi,
               ABONE_ADEDI::BIGINT AS abone_adedi,
               CASE WHEN ORTALAMA_TUKETIM::DOUBLE < {IMPOSSIBLE_M3}
                    THEN ORTALAMA_TUKETIM::DOUBLE END AS toplam_tuketim_m3
        FROM raw_tuketim
    """,
    # Identical rows are real records that must be summed, so nothing is removed.
    "abone": f"""
        SELECT YIL::INTEGER AS yil,
               {clean("ILCE_ADI")} AS ilce,
               {clean("ABONE_TIPI_ADI")} AS abone_tipi,
               ABONE_SAYISI::BIGINT AS abone_sayisi
        FROM raw_abone
    """,
    "tarife": f"""
        SELECT strptime(GECERLILIK_TARIHI, '%m/%d/%Y %I:%M:%S %p')::DATE AS gecerlilik_tarihi,
               {clean("TUR")} AS tur,
               {clean("ABONE_TIPI")} AS abone_tipi,
               {clean("BARAJ_METRE_KUP")} AS kademe,
               regexp_extract(BARAJ_METRE_KUP, '(\\d+)\\s*-', 1)::INTEGER AS kademe_alt_m3,
               TRY_CAST(regexp_extract(BARAJ_METRE_KUP, '-\\s*(\\d+)', 1) AS INTEGER)
                   AS kademe_ust_m3,
               SU_FIYATI::DOUBLE AS su_fiyati,
               ATIKSU_FIYATI::DOUBLE AS atiksu_fiyati
        FROM raw_tarife
    """,
    # One row per month and source. max() removes repeated rows and picks the
    # larger value for the few keys whose values differ.
    "uretim": f"""
        SELECT YIL::INTEGER AS yil,
               AY::INTEGER AS ay,
               {clean("URETIM_KAYNAGI")} AS kaynak,
               max(URETIM_MIKTARI::DOUBLE) AS uretim_m3
        FROM raw_uretim
        GROUP BY ALL
    """,
}


def count(con, sql: str) -> int:
    return con.execute(sql).fetchone()[0]


def main() -> None:
    con = load()
    DB_PATH.unlink(missing_ok=True)
    con.execute(f"ATTACH '{DB_PATH}' AS su")

    for table in FILES:
        con.execute(f"CREATE TABLE su.{table} AS {TABLES[table]} ORDER BY ALL")
        raw_rows = count(con, f"SELECT count(*) FROM raw_{table}")
        rows = count(con, f"SELECT count(*) FROM su.{table}")
        fingerprint = count(con, f"SELECT bit_xor(hash(t)) FROM su.{table} AS t")
        print(f"{table}: {raw_rows:,} raw rows -> {rows:,} rows, fingerprint {fingerprint}")

    dropped = count(
        con,
        f"SELECT count(*) FROM raw_tuketim WHERE ORTALAMA_TUKETIM::DOUBLE >= {IMPOSSIBLE_M3}",
    )
    print(f"impossible consumption values set to NULL: {dropped:,}")

    for table, column in [
        ("tuketim", "ABONE_TIPI"),
        ("tuketim", "MAHALLE"),
        ("abone", "ABONE_TIPI_ADI"),
        ("tarife", "ABONE_TIPI"),
    ]:
        changed = count(
            con, f"SELECT count(*) FROM raw_{table} WHERE {column} <> {clean(column)}"
        )
        print(f"{table}.{column}: whitespace cleaned in {changed:,} rows")


if __name__ == "__main__":
    main()
