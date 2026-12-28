"""The baseline system: one model call, then the SQL is run once."""

import json
import time
from pathlib import Path

import duckdb

from config import EFFORT, MAX_TOKENS, MODEL, STATUSES
from llm import cost_usd
from safety.connection import connect_readonly
from safety.execute import execute
from safety.rules import RejectedSQL
from tools.tools import error_text

ANSWER_SCHEMA = {
    "type": "object",
    "properties": {
        "status": {"type": "string", "enum": list(STATUSES)},
        "sql": {"anyOf": [{"type": "string"}, {"type": "null"}]},
        "reason": {"type": "string"},
    },
    "required": ["status", "sql", "reason"],
    "additionalProperties": False,
}


def parse_answer(response) -> dict | None:
    """Return the structured answer, or None if the output is not usable."""
    # Thinking blocks come first; the JSON is in the last text block.
    texts = [block.text for block in response.content if block.type == "text"]
    try:
        answer = json.loads(texts[-1])
        status, sql, reason = answer["status"], answer["sql"], answer["reason"]
    except (IndexError, ValueError, KeyError, TypeError):
        return None
    if status not in STATUSES or not isinstance(reason, str):
        return None
    if status == "answer" and not (isinstance(sql, str) and sql.strip()):
        return None
    return answer


def ask(client, question: str, system_prompt: str, db_path: Path) -> dict:
    """Answer one question and return everything worth recording.

    "failure" is set when there is no usable answer. API errors are raised.
    """
    start = time.perf_counter()
    response = client.messages.create(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        system=system_prompt,
        messages=[{"role": "user", "content": question}],
        output_config={
            "effort": EFFORT,
            "format": {"type": "json_schema", "schema": ANSWER_SCHEMA},
        },
    )
    usage = response.usage
    record = {
        "question": question,
        "status": None,
        "sql": None,
        "reason": None,
        "result": None,
        "failure": None,
        "stop_reason": response.stop_reason,
        "input_tokens": usage.input_tokens,
        "output_tokens": usage.output_tokens,
        "cost_usd": cost_usd(usage.input_tokens, usage.output_tokens),
        "model": MODEL,
        "effort": EFFORT,
    }

    # max_tokens, refusal and the like: whatever text there is, is not an answer.
    if response.stop_reason != "end_turn":
        record["failure"] = f"stopped: {response.stop_reason}"
    elif (answer := parse_answer(response)) is None:
        record["failure"] = "invalid_output"
    else:
        record["status"], record["reason"] = answer["status"], answer["reason"]
        # Only an answer has a table. SQL sent with another status is ignored.
        if answer["status"] == "answer":
            record["sql"] = answer["sql"]
            try:
                with connect_readonly(db_path) as con:
                    record["result"] = execute(con, answer["sql"])
            except (duckdb.Error, RejectedSQL) as error:
                record["failure"] = error_text(error)
            except Exception as error:
                # For example a value Python cannot represent.
                record["failure"] = f"unreadable result: {type(error).__name__}"

    record["seconds"] = round(time.perf_counter() - start, 3)
    return record
