import json
import time

import duckdb
import pytest

from safety.connection import connect_readonly
from safety.execute import MAX_CELL_CHARS, MAX_TOTAL_CHARS, execute
from safety.rules import RejectedSQL


@pytest.fixture
def con(tmp_path):
    path = tmp_path / "test.duckdb"
    with duckdb.connect(str(path)) as setup:
        setup.execute("CREATE TABLE t AS SELECT range AS x FROM range(300)")
    with connect_readonly(path) as connection:
        yield connection


def test_result_shape(con):
    result = execute(con, "SELECT x, x * 1.5 AS y FROM t ORDER BY x LIMIT 2")
    assert result == {"columns": ["x", "y"], "rows": [[0, 0.0], [1, 1.5]], "truncated": False}


def test_rule_is_applied(con):
    with pytest.raises(RejectedSQL):
        execute(con, "DROP TABLE t")


def test_long_query_is_interrupted_and_connection_stays_usable(con):
    started = time.monotonic()
    with pytest.raises(RejectedSQL, match="bitmedi"):
        execute(con, "SELECT count(*) FROM range(10000000) a, range(10000000) b", timeout_s=0.5)
    assert time.monotonic() - started < 5
    assert execute(con, "SELECT count(*) FROM t")["rows"] == [[300]]


def test_only_200_rows_are_returned(con):
    result = execute(con, "SELECT x FROM t")
    assert len(result["rows"]) == 200
    assert result["truncated"]


def test_exactly_200_rows_are_not_marked_as_cut(con):
    assert not execute(con, "SELECT x FROM t LIMIT 200")["truncated"]


def test_huge_cell_is_cut(con):
    result = execute(con, "SELECT repeat('a', 50000000) AS big")
    assert len(result["rows"][0][0]) == MAX_CELL_CHARS + 1


def test_huge_list_is_cut(con):
    result = execute(con, "SELECT range(1000000) AS big")
    assert len(result["rows"][0][0]) == MAX_CELL_CHARS + 1


def test_total_size_is_limited(con):
    result = execute(con, "SELECT repeat('a', 400) AS a, x FROM t")
    assert len(json.dumps(result["rows"])) <= MAX_TOTAL_CHARS + 1000
    assert result["truncated"]
