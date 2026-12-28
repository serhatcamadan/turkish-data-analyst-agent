"""The three database tools. Each returns text and never raises.

Every call opens its own connection, so a timeout cannot interrupt another call.
"""

import json
import re
from pathlib import Path

import duckdb

from safety.connection import connect_readonly
from safety.execute import execute
from safety.rules import RejectedSQL
from tools.schema import TABLES

ROWS_SHOWN = 20
MAX_ERROR_CHARS = 500
# Two or more path parts, so that a lone "/" in a message survives.
PATH_PATTERN = re.compile(r"(?:/[^/\s'\"]+){2,}/?")


def error_text(error: Exception) -> str:
    """A short message without server paths, for the model to act on."""
    # DuckDB repeats the query after "LINE n:"; the model already has it.
    message = str(error).split("\nLINE ")[0].strip()
    return "HATA: " + PATH_PATTERN.sub("<yol>", message)[:MAX_ERROR_CHARS]


def answer_result(db_path: Path, sql: str) -> tuple[dict | None, str | None]:
    """Run the SQL an answer came with: (result, None), or (None, failure).

    Both systems use this, so the table is built and fails in the same way.
    """
    try:
        with connect_readonly(db_path) as con:
            return execute(con, sql), None
    except (duckdb.Error, RejectedSQL) as error:
        return None, error_text(error)
    except Exception as error:
        # For example a value Python cannot represent.
        return None, f"unreadable result: {type(error).__name__}"


def list_tables() -> str:
    return "\n".join(f"{name}: {table['summary']}" for name, table in TABLES.items())


def describe_table(db_path: Path, name: str) -> str:
    table = TABLES.get(name)
    # The name goes into SQL below, so only known names get through.
    if table is None:
        return f"HATA: Böyle bir tablo yok. Tablolar: {', '.join(TABLES)}"

    lines = [f"{name}: {table['summary']}", "", "Sütunlar:"]
    try:
        with connect_readonly(db_path) as con:
            types = dict(
                execute(
                    con,
                    "SELECT column_name, data_type FROM information_schema.columns "
                    f"WHERE table_name = '{name}'",
                )["rows"]
            )
            for column, meaning in table["columns"].items():
                common = execute(
                    con,
                    f"SELECT {column} FROM {name} WHERE {column} IS NOT NULL "
                    f"GROUP BY {column} ORDER BY count(*) DESC, {column} LIMIT 3",
                )["rows"]
                examples = ", ".join(str(row[0]) for row in common)
                lines.append(f"- {column} ({types[column]}): {meaning}. Örnek: {examples}")
    except (duckdb.Error, RejectedSQL) as error:
        return error_text(error)

    lines += ["", "Dikkat:", *(f"- {note}" for note in table["notes"])]
    return "\n".join(lines)


def run_sql(db_path: Path, sql: str) -> str:
    try:
        with connect_readonly(db_path) as con:
            result = execute(con, sql)
    except (duckdb.Error, RejectedSQL) as error:
        return error_text(error)
    except Exception as error:
        # For example a value Python cannot represent. The agent must go on.
        return f"HATA: Sonuç okunamadı ({type(error).__name__}). Sorguyu değiştir."

    count = len(result["rows"])
    return json.dumps(
        {
            "columns": result["columns"],
            "rows": result["rows"][:ROWS_SHOWN],
            "row_count": f"en az {count}" if result["truncated"] else count,
        },
        ensure_ascii=False,
    )
