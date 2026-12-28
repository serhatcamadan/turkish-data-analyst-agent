"""Run one checked query with a time limit and limits on the size of the result."""

import json
import threading
from datetime import date
from decimal import Decimal

import duckdb

from safety.rules import RejectedSQL, check_single_select

MAX_ROWS = 200
TIMEOUT_SECONDS = 10
MAX_CELL_CHARS = 500
MAX_TOTAL_CHARS = 20_000


def to_cell(value):
    """Turn a value into something JSON can hold, cut to MAX_CELL_CHARS."""
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, date):
        return value.isoformat()
    text = str(value)
    return text if len(text) <= MAX_CELL_CHARS else text[:MAX_CELL_CHARS] + "…"


def execute(
    con: duckdb.DuckDBPyConnection,
    sql: str,
    max_rows: int = MAX_ROWS,
    timeout_s: float = TIMEOUT_SECONDS,
) -> dict:
    """Return {"columns", "rows", "truncated"}.

    The connection must not be shared: a timeout interrupts whatever runs on it.
    """
    check_single_select(sql)
    # DuckDB has no time limit of its own.
    timer = threading.Timer(timeout_s, con.interrupt)
    timer.start()
    try:
        cursor = con.execute(sql)
        columns = [to_cell(column[0]) for column in cursor.description]
        # One extra row tells whether there were more.
        fetched = cursor.fetchmany(max_rows + 1)
    except duckdb.InterruptException:
        raise RejectedSQL(f"Sorgu {timeout_s} saniyede bitmedi. Daha dar bir sorgu yaz.") from None
    finally:
        timer.cancel()

    rows = []
    size = len(json.dumps(columns, ensure_ascii=False))
    for values in fetched[:max_rows]:
        row = [to_cell(value) for value in values]
        size += len(json.dumps(row, ensure_ascii=False))
        if size > MAX_TOTAL_CHARS:
            break
        rows.append(row)
    return {"columns": columns, "rows": rows, "truncated": len(rows) < len(fetched)}
