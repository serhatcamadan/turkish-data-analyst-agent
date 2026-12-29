"""The owner's view of what was asked. Behind a password, and only for reading.

Without ADMIN_PASSWORD none of these addresses exist.
"""

import base64
import json
import secrets
import threading
import time
from collections import deque
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse, JSONResponse, Response

MIN_PASSWORD_CHARS = 12
MAX_WRONG = 10
WRONG_WINDOW_SECONDS = 900
SHOWN = 200
STATIC_DIR = Path(__file__).parent / "static"


def read_log(path: Path) -> list[dict]:
    if not path.exists():
        return []
    records = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            records.append(json.loads(line))
        except ValueError:
            continue  # a line cut off by a crash or a full disk
    return records


def summary(records: list[dict]) -> dict:
    """The newest questions first, with what they cost."""
    day_ago = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    today = [r for r in records if r.get("recorded_at", "") > day_ago]
    keys = ("recorded_at", "question", "status", "reason", "sql", "failure", "cost_usd", "seconds")
    return {
        "total": len(records),
        "total_cost_usd": sum(r.get("cost_usd") or 0 for r in records),
        "day": len(today),
        "day_cost_usd": sum(r.get("cost_usd") or 0 for r in today),
        "records": [{key: r.get(key) for key in keys} for r in reversed(records[-SHOWN:])],
    }


def password_of(header: str) -> bytes | None:
    """The password in a Basic authorization header. The user name is not used."""
    scheme, _, encoded = header.partition(" ")
    if scheme.lower() != "basic":
        return None
    try:
        _, separator, password = base64.b64decode(encoded, validate=True).partition(b":")
    except ValueError:
        return None
    return password if separator else None


def admin_router(password: str, log_path: Path) -> APIRouter:
    router = APIRouter()
    wrong: dict[str, deque] = {}
    lock = threading.Lock()

    def refusal(request: Request) -> Response | None:
        """None for the owner, otherwise the response to give instead."""
        address = request.client.host if request.client else "unknown"
        given = password_of(request.headers.get("authorization", ""))
        with lock:
            now = time.monotonic()
            failures = wrong.setdefault(address, deque())
            while failures and failures[0] <= now - WRONG_WINDOW_SECONDS:
                failures.popleft()
            if len(failures) >= MAX_WRONG:
                return Response("Çok fazla hatalı deneme. Biraz sonra tekrar deneyin.", 429)
            if given is not None and secrets.compare_digest(given, password.encode()):
                return None
            # A first visit sends no password; that is not a wrong guess.
            if given is not None:
                failures.append(now)
        return Response("Parola gerekli.", 401,
                        {"WWW-Authenticate": 'Basic realm="admin", charset="UTF-8"'})

    @router.get("/admin")
    def admin_page(request: Request):
        return refusal(request) or FileResponse(STATIC_DIR / "admin.html")

    @router.get("/admin/log")
    def admin_log(request: Request):
        refused = refusal(request)
        if refused:
            return refused
        return JSONResponse(summary(read_log(log_path)), headers={"Cache-Control": "no-store"})

    return router
