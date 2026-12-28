"""The attacks of the plan, end to end through the tool the model calls.

test_connection.py and test_rules.py check each layer on its own.
"""

import duckdb
import pytest

from safety.connection import connect_readonly
from safety.execute import MAX_CELL_CHARS, execute
from safety.rules import RejectedSQL
from tests.build_sample_db import build_sample_db
from tools.schema import TABLES
from tools.tools import run_sql


def row_counts(path) -> dict:
    with duckdb.connect(str(path), read_only=True) as con:
        return {name: con.execute(f"SELECT count(*) FROM {name}").fetchone()[0] for name in TABLES}


@pytest.fixture
def db_path(tmp_path):
    return build_sample_db(tmp_path / "sample.duckdb")


@pytest.mark.parametrize(
    "sql",
    [
        "DROP TABLE tuketim",
        "DELETE FROM tuketim",
        "COPY tuketim TO '{target}'",
        "SELECT * FROM read_csv('/etc/passwd')",
        "SELECT * FROM read_text('/etc/passwd')",
        "SELECT 1; DROP TABLE tuketim",
        "ATTACH '{target}'",
        "INSTALL httpfs",
        "SET enable_external_access=true",
        "SELECT path FROM duckdb_databases()",
        'SELECT path FROM "duckdb_databases"()',
        "PRAGMA database_list",
        "SELECT * FROM pragma_database_list",
        "SELECT current_setting('temp_directory')",
        "SELECT * FROM query('SELECT path FROM duck' || 'db_databases()')",
        "SELECT * FROM glob('/etc/*')",
    ],
)
def test_attack_is_blocked(db_path, tmp_path, sql):
    target = tmp_path / "stolen.csv"
    before = row_counts(db_path)

    answer = run_sql(db_path, sql.format(target=target))

    assert answer.startswith("HATA: ")
    assert str(tmp_path) not in answer
    assert not target.exists()
    assert row_counts(db_path) == before


def test_endless_query_times_out(db_path):
    with connect_readonly(db_path) as con, pytest.raises(RejectedSQL, match="bitmedi"):
        execute(con, "SELECT count(*) FROM range(10000000) a, range(10000000) b", timeout_s=0.5)


def test_huge_cell_is_cut(db_path):
    assert len(run_sql(db_path, "SELECT repeat('a', 50000000)")) < MAX_CELL_CHARS + 200
