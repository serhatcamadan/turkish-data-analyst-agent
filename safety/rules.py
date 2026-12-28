"""Allow exactly one SELECT statement, as parsed by DuckDB itself.

The error messages are read by the model, so they are in Turkish.
"""

import re

import duckdb

# These are valid SELECTs that reveal server paths, or run SQL built from
# strings and so hide those names. A name list is the weakest layer: the database
# also has to live at a path that says nothing about the server (Docker).
BLOCKED = re.compile(r"duckdb_|pragma|current_setting|\bquery(_table)?\b|serialized_sql", re.IGNORECASE)


class RejectedSQL(ValueError):
    pass


def check_single_select(sql: str) -> None:
    """Raise RejectedSQL unless sql is one SELECT (WITH included).

    A syntax error raises duckdb.ParserException.
    """
    statements = duckdb.extract_statements(sql)
    if len(statements) != 1:
        raise RejectedSQL("Tek bir sorgu gönder.")
    if statements[0].type != duckdb.StatementType.SELECT:
        raise RejectedSQL("Yalnızca SELECT sorgusu çalıştırılabilir.")
    if BLOCKED.search(sql):
        raise RejectedSQL("Sistem bilgisi veren fonksiyonlar kullanılamaz. Yalnızca veri tablolarını sorgula.")
