"""The SELECT rule must hold without the connection settings behind it."""

import pytest

from safety.rules import RejectedSQL, check_single_select


@pytest.mark.parametrize(
    "sql",
    [
        "DROP TABLE t",
        "DELETE FROM t",
        "UPDATE t SET x = 2",
        "INSERT INTO t VALUES (2)",
        "CREATE TABLE u AS SELECT 1",
        "COPY t TO 'x.csv'",
        "ATTACH 'other.duckdb'",
        "INSTALL httpfs",
        "SET enable_external_access = true",
        "SELECT 1; DROP TABLE t",
        "SELECT 1; SELECT 2",
        "/* SELECT */ DROP TABLE t",
        "WITH a AS (SELECT 1) DELETE FROM t",
        "EXPLAIN SELECT 1",
        "",
    ],
)
def test_rejected(sql):
    with pytest.raises(RejectedSQL):
        check_single_select(sql)


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT 1",
        "SELECT 1;",
        "select x from t -- drop table t",
        "SELECT 'DROP TABLE t' AS note",
        "WITH a AS (SELECT 1 AS x) SELECT x FROM a",
        "SELECT a.x, count(*) FROM t a JOIN t b USING (x) GROUP BY a.x",
        "SELECT x, rank() OVER (ORDER BY x) FROM t",
        "SELECT 1 UNION ALL SELECT 2",
    ],
)
def test_accepted(sql):
    check_single_select(sql)
