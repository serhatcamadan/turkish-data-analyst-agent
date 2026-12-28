"""One question to the agent, recorded in the same shape as single_call.ask."""

import time
from pathlib import Path

from agent.loop import run_agent
from config import EFFORT, MODEL
from llm import cost_usd
from tools.tools import answer_result


def ask(client, question: str, system_prompt: str, db_path: Path,
        steps: list | None = None) -> dict:
    """Answer one question and return everything worth recording.

    "failure" is set when there is no usable answer. API errors are raised.
    """
    steps = [] if steps is None else steps
    start = time.perf_counter()
    outcome = run_agent(client, question, system_prompt, db_path, steps)

    input_tokens = sum(step["input_tokens"] for step in steps)
    output_tokens = sum(step["output_tokens"] for step in steps)
    record = {
        "question": question,
        "status": None,
        "sql": None,
        "reason": None,
        "result": None,
        "failure": None,
        "stop_reason": outcome["stop_reason"],
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "cost_usd": cost_usd(input_tokens, output_tokens),
        "model": MODEL,
        "effort": EFFORT,
        "steps": steps,
    }

    answer = outcome["answer"]
    if answer is None:
        record["failure"] = f"stopped: {outcome['stop_reason']}"
    else:
        record["status"], record["reason"] = answer["status"], answer["text"]
        # Only an answer has a table. SQL sent with another status is ignored.
        if answer["status"] == "answer":
            sql = answer["sql"]
            if sql and sql.strip():
                record["sql"] = sql
                # Run again by the code: the model never writes the table.
                record["result"], record["failure"] = answer_result(db_path, sql)
            else:
                record["failure"] = "invalid_output"

    record["seconds"] = round(time.perf_counter() - start, 3)
    return record
