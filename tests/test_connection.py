"""The connection settings must hold without the SELECT rule in front of them."""

import duckdb
import pytest

from safety.connection import connect_readonly


@pytest.fixture
def db_path(tmp_path):
    path = tmp_path / "test.duckdb"
    with duckdb.connect(str(path)) as con:
        con.execute("CREATE TABLE t AS SELECT 1 AS x")
    return path


@pytest.fixture
def con(db_path):
    with connect_readonly(db_path) as connection:
        yield connection


def test_reading_tables_works(con):
    assert con.execute("SELECT x FROM t").fetchall() == [(1,)]


@pytest.mark.parametrize(
    "sql",
    [
        "DROP TABLE t",
        "DELETE FROM t",
        "SELECT * FROM read_text('{secret}')",
        "SELECT * FROM read_csv('{secret}')",
        "SELECT * FROM '{secret}'",
        "COPY t TO '{target}'",
        "ATTACH '{target}' AS other",
        "INSTALL httpfs",
        "SET enable_external_access = true",
        "SET lock_configuration = false",
        "SET memory_limit = '100GB'",
    ],
)
def test_attack_is_stopped_by_settings_alone(con, tmp_path, sql):
    secret = tmp_path / "secret.csv"
    secret.write_text("key\nvalue\n")
    target = tmp_path / "out.csv"

    with pytest.raises(duckdb.Error):
        con.execute(sql.format(secret=secret, target=target)).fetchall()

    assert not target.exists()
    assert con.execute("SELECT count(*) FROM t").fetchone() == (1,)


def test_second_connection_can_open_while_first_is_open(con, db_path):
    with connect_readonly(db_path) as other:
        assert other.execute("SELECT x FROM t").fetchall() == [(1,)]
