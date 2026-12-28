"""The web API of the agent. Start it with: uv run uvicorn api.app:create_app --factory"""

import logging
import math
import os
import sqlite3
import threading
from datetime import date
from pathlib import Path

import anthropic
from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from agent.answer import ask
from agent.prompt import agent_prompt
from api.limits import Limits
from data.build_db import DB_PATH
from llm import cost_usd
from run_log import append_record

MAX_QUESTION_CHARS = 300
# Questions answered at the same time. One can take up to a minute.
MAX_RUNNING = 2
STATIC_DIR = Path(__file__).parent / "static"
# The page loads nothing from elsewhere and runs no inline script, so text that
# slipped into the page as markup still could not run.
SECURITY_HEADERS = {
    "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}
# Where the site writes. Everything else can be read only.
STATE_DIR = Path(__file__).parent.parent / "var"

# Messages the user sees. Technical details only go to the log.
EMPTY_QUESTION = "Lütfen bir soru yazın."
LONG_QUESTION = f"Soru en fazla {MAX_QUESTION_CHARS} karakter olabilir."
BAD_REQUEST = "İstek anlaşılamadı."
BUSY = "Şu anda başka sorular cevaplanıyor. Lütfen biraz sonra tekrar deneyin."
UNAVAILABLE = "Şu anda cevap veremiyorum. Lütfen biraz sonra tekrar deneyin."
NO_ANSWER = "Bu soruyu cevaplayamadım. Soruyu daha açık yazıp tekrar deneyebilirsiniz."

LIMIT_MESSAGES = {
    "address": "Çok sık soru sordunuz. Lütfen bir saat sonra tekrar deneyin.",
    "day": "Bugünlük soru sınırı doldu. Lütfen yarın tekrar deneyin.",
}

log = logging.getLogger("uvicorn.error")


class Question(BaseModel):
    question: str


def error(status_code: int, message: str) -> JSONResponse:
    return JSONResponse({"error": message}, status_code=status_code)


def json_cell(value):
    """JSON has no NaN or infinity, but a query can return them."""
    return str(value) if isinstance(value, float) and not math.isfinite(value) else value


def public_reply(record: dict) -> dict:
    """The part of a record the user may see. A failed one shows no technical detail."""
    failed = bool(record["failure"])
    result = None if failed else record["result"]
    if result:
        result = result | {"rows": [[json_cell(v) for v in row] for row in result["rows"]]}
    return {
        "status": None if failed else record["status"],
        "answer": NO_ANSWER if failed else record["reason"],
        "table": result,
        "sql": None if failed else record["sql"],
        "steps": [
            {"tool": call["tool"], "input": call["input"], "failed": call["is_error"]}
            for step in record["steps"]
            for call in step["calls"]
            if call["tool"] != "submit_answer"
        ],
        "seconds": record["seconds"],
        "cost_usd": record["cost_usd"],
    }


def log_question(path: Path, lock: threading.Lock, record: dict) -> None:
    """Keep what was asked and what it cost. No address, and no result rows.

    A full disk must not throw away an answer that has been paid for.
    """
    record = {key: value for key, value in record.items() if key != "result"}
    try:
        with lock:
            append_record(path, record)
    except OSError:
        log.exception("The question could not be logged")


def record_spending(limits: Limits, usd: float) -> None:
    """A full disk must not throw away an answer that has been paid for."""
    try:
        limits.spend(usd)
    except sqlite3.Error:
        log.exception("The cost of a question could not be recorded")


def create_app(client=None, db_path: Path | None = None) -> FastAPI:
    db_path = Path(db_path or os.environ.get("SU_DB_PATH") or DB_PATH)
    if not db_path.exists():
        raise RuntimeError(f"{db_path} is missing: uv run python -m data.build_db")
    if client is None:
        load_dotenv(override=True)
        if not os.environ.get("ANTHROPIC_API_KEY"):
            raise RuntimeError("ANTHROPIC_API_KEY is missing")
        # Fewer retries than the default: someone is waiting for the answer.
        client = anthropic.Anthropic(max_retries=1)

    state_dir = Path(os.environ.get("STATE_DIR") or STATE_DIR)
    limits = Limits(state_dir / "limits.sqlite")
    questions, writing = state_dir / "questions.jsonl", threading.Lock()
    running = threading.BoundedSemaphore(MAX_RUNNING)
    # No generated documentation pages: nothing but the page and its two routes.
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def add_security_headers(request, call_next):
        response = await call_next(request)
        response.headers.update(SECURITY_HEADERS)
        return response

    @app.get("/")
    def page():
        return FileResponse(STATIC_DIR / "index.html")

    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @app.exception_handler(RequestValidationError)
    def bad_request(request, exception):
        return error(400, BAD_REQUEST)

    @app.get("/health")
    def health():
        return {"status": "ok"}

    # A plain def: FastAPI runs it in a thread, so a slow question blocks no one else.
    @app.post("/ask")
    def ask_question(body: Question, request: Request):
        question = body.question.strip()
        if not question:
            return error(400, EMPTY_QUESTION)
        if len(question) > MAX_QUESTION_CHARS:
            return error(400, LONG_QUESTION)
        if not running.acquire(blocking=False):
            return error(503, BUSY)
        steps = []
        try:
            # Behind a proxy this is the proxy's address unless uvicorn is told to
            # trust its forwarding header; a header from anyone else is not read.
            full = limits.take(request.client.host if request.client else "unknown")
            if full:
                return error(429, LIMIT_MESSAGES[full])
            # The live site uses the real date; only the evaluation fixes it.
            record = ask(client, question, agent_prompt(date.today()), db_path, steps)
        except Exception as problem:
            log.exception("The question could not be answered")
            # The calls made before the error have been paid for.
            used = [sum(step[key] for step in steps) for key in ("input_tokens", "output_tokens")]
            record_spending(limits, cost_usd(*used))
            log_question(questions, writing, {
                "question": question, "failure": f"error: {type(problem).__name__}",
                "input_tokens": used[0], "output_tokens": used[1],
                "cost_usd": cost_usd(*used), "steps": steps,
            })
            return error(502, UNAVAILABLE)
        finally:
            running.release()
        record_spending(limits, record["cost_usd"])
        log_question(questions, writing, record)
        if record["failure"]:
            log.warning("No answer: %s", record["failure"])
        return public_reply(record)

    return app
