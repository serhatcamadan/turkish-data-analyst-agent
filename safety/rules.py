"""Allow exactly one SELECT statement, as parsed by DuckDB itself.

The error messages are read by the model, so they are in Turkish.
"""

import duckdb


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
