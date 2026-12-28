"""Open the database so that even a hostile query cannot do damage.

These settings are one layer; the single SELECT rule is another.
"""

from pathlib import Path

import duckdb

SETTINGS = {
    # No files, URLs, ATTACH or COPY.
    "enable_external_access": "false",
    "autoinstall_known_extensions": "false",
    "autoload_known_extensions": "false",
    "allow_community_extensions": "false",
    "memory_limit": "1GB",
    "threads": "2",
    "max_temp_directory_size": "1GB",
    # A query cannot undo any of the above.
    "lock_configuration": "true",
}


def connect_readonly(path: Path | str) -> duckdb.DuckDBPyConnection:
    # Everything is passed at connect time: a SET afterwards would fail on a
    # second connection to the same file, which shares the locked configuration.
    return duckdb.connect(str(path), read_only=True, config=dict(SETTINGS))
