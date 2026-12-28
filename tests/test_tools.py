import json

import duckdb
import pytest

from tests.build_sample_db import build_sample_db
from tools.schema import TABLES
from tools.tools import describe_table, error_text, list_tables, run_sql


@pytest.fixture(scope="module")
def db_path(tmp_path_factory):
    return build_sample_db(tmp_path_factory.mktemp("db") / "sample.duckdb")


def test_list_tables_names_every_table():
    text = list_tables()
    assert all(name in text for name in TABLES)


def test_schema_matches_the_database(db_path):
    with duckdb.connect(str(db_path), read_only=True) as con:
        for name, table in TABLES.items():
            columns = [row[0] for row in con.execute(f"DESCRIBE {name}").fetchall()]
            assert list(table["columns"]) == columns


@pytest.mark.parametrize("name", TABLES)
def test_describe_table(db_path, name):
    text = describe_table(db_path, name)
    assert not text.startswith("HATA")
    assert "Örnek:" in text and "Dikkat:" in text


def test_describe_rejects_unknown_names(db_path):
    assert describe_table(db_path, "x'; DROP TABLE abone; --").startswith("HATA")


def test_run_sql_shows_20_rows_and_the_total(db_path):
    result = json.loads(run_sql(db_path, "SELECT * FROM tuketim"))
    assert len(result["rows"]) == 20
    assert result["row_count"] == "en az 200"


@pytest.mark.parametrize(
    "sql",
    ["SELEC 1", "SELECT yok FROM tuketim", "DROP TABLE tuketim", "SELECT CAST('a' AS INTEGER)"],
)
def test_run_sql_returns_errors_as_text(db_path, sql):
    assert run_sql(db_path, sql).startswith("HATA: ")


def test_missing_column_is_named(db_path):
    assert "ilce_adi" in run_sql(db_path, "SELECT ilce_adi FROM tuketim")


def test_server_paths_are_removed_from_errors(db_path):
    assert str(db_path.parent) not in run_sql(db_path, f"SELECT * FROM read_csv('{db_path}')")
    assert error_text(ValueError("Cannot open /srv/app/data/su.duckdb")) == "HATA: Cannot open <yol>"
