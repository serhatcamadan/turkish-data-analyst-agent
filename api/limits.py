"""How many questions are let through, per address and for the whole site, and
how much they may cost in a day."""

import hashlib
import hmac
import secrets
import sqlite3
import time
from contextlib import closing
from pathlib import Path

PER_ADDRESS = 10
ADDRESS_WINDOW_SECONDS = 3600
# For all visitors together.
PER_DAY = 50
# Dollars spent in a day, after which no new question reaches the model. The cost
# is known only afterwards, so the questions already running can go past it.
DAILY_USD = 0.20
DAY_SECONDS = 86_400


class Limits:
    """Kept in a file, so that a restart does not give the day's questions back."""

    def __init__(self, path: Path, clock=time.time):
        self.path = path
        self.clock = clock
        # Addresses are stored only as keyed hashes, and the key never leaves memory.
        # After a restart the hourly count of an address therefore starts again.
        self.key = secrets.token_bytes(32)
        path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(path)) as con, con:
            con.execute("CREATE TABLE IF NOT EXISTS questions (asked_at REAL, address TEXT)")
            con.execute("CREATE TABLE IF NOT EXISTS spending (spent_at REAL, usd REAL)")

    def spend(self, usd: float) -> None:
        """Record what a question cost."""
        with closing(sqlite3.connect(self.path)) as con, con:
            con.execute("INSERT INTO spending VALUES (?, ?)", (self.clock(), usd))

    def take(self, address: str) -> str | None:
        """Count one question and return None, or return which limit is full."""
        now = self.clock()
        hashed = hmac.new(self.key, address.encode(), hashlib.sha256).hexdigest()
        with closing(sqlite3.connect(self.path, isolation_level=None)) as con:
            # Holds the write lock, so two requests cannot both take the last place.
            con.execute("BEGIN IMMEDIATE")
            con.execute("DELETE FROM questions WHERE asked_at <= ?", (now - DAY_SECONDS,))
            total = con.execute("SELECT count(*) FROM questions").fetchone()[0]
            own = con.execute(
                "SELECT count(*) FROM questions WHERE address = ? AND asked_at > ?",
                (hashed, now - ADDRESS_WINDOW_SECONDS),
            ).fetchone()[0]

            con.execute("DELETE FROM spending WHERE spent_at <= ?", (now - DAY_SECONDS,))
            spent = con.execute("SELECT total(usd) FROM spending").fetchone()[0]

            full = ("day" if total >= PER_DAY or spent >= DAILY_USD
                    else "address" if own >= PER_ADDRESS else None)
            if full is None:
                con.execute("INSERT INTO questions VALUES (?, ?)", (now, hashed))
            con.execute("COMMIT")
        return full
