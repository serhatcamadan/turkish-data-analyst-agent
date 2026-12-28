"""The agent: call the model, run the tools it asks for, repeat until it submits an answer."""

import time
from pathlib import Path

from agent.definitions import TOOL_DEFINITIONS
from config import EFFORT, MAX_TOKENS, MODEL
from tools.tools import describe_table, list_tables, run_sql

# Limits per question. Starting values, to be tuned from the logs.
MAX_STEPS = 8  # model calls
# Time and tokens are checked before each call, so the last one can overshoot.
TIME_LIMIT_SECONDS = 60
MAX_TOTAL_TOKENS = 60_000  # input and output, over all calls
MAX_SQL_ERRORS = 3
# How much of a text goes into the log.
MAX_LOG_CHARS = 500
# For one request. A hung request is an API error, not the model's: it is raised.
REQUEST_TIMEOUT_SECONDS = 60
# Sent once, when the model ends its turn without submit_answer.
REMINDER = "Cevabı düz metinle değil, submit_answer aracını çağırarak teslim et."


def execute_tool(db_path: Path, name: str, args: dict) -> str:
    """Run one database tool. Errors come back as text for the model to act on."""
    if name == "list_tables":
        return list_tables()
    if name == "describe_table":
        return describe_table(db_path, args["table"])
    if name == "run_sql":
        return run_sql(db_path, args["sql"])
    return f"HATA: Böyle bir araç yok: {name}"


def run_agent(client, question: str, system_prompt: str, db_path: Path,
              steps: list | None = None) -> dict:
    """Return {"stop_reason", "answer"}; answer is the submit_answer input, or None.

    One entry per model call is appended to `steps` as it happens, so that the
    caller still knows what was spent when an API error is raised.
    """
    steps = [] if steps is None else steps
    # Only ever appended to: the API rejects thinking blocks sent back after an edited history.
    messages = [{"role": "user", "content": question}]
    reminded = False
    sql_errors = 0
    tokens = 0
    start = time.monotonic()

    for _ in range(MAX_STEPS):
        if time.monotonic() - start >= TIME_LIMIT_SECONDS:
            return {"stop_reason": "time", "answer": None}
        if tokens >= MAX_TOTAL_TOKENS:
            return {"stop_reason": "budget", "answer": None}

        called_at = time.monotonic()
        response = client.messages.create(
            model=MODEL,
            max_tokens=MAX_TOKENS,
            system=system_prompt,
            tools=TOOL_DEFINITIONS,
            messages=messages,
            output_config={"effort": EFFORT},
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
        usage = response.usage
        tokens += usage.input_tokens + usage.output_tokens
        text = "".join(block.text for block in response.content if block.type == "text")
        step = {
            "step": len(steps) + 1,
            "stop_reason": response.stop_reason,
            "input_tokens": usage.input_tokens,
            "output_tokens": usage.output_tokens,
            "seconds": round(time.monotonic() - called_at, 3),
            "text": text[:MAX_LOG_CHARS],
            "calls": [],
        }
        steps.append(step)
        # The whole content, thinking blocks included and unchanged.
        if response.content:
            messages.append({"role": "assistant", "content": response.content})

        if response.stop_reason == "end_turn":
            if reminded:
                return {"stop_reason": "no_structured_answer", "answer": None}
            reminded = True
            messages.append({"role": "user", "content": REMINDER})
            continue
        # max_tokens, refusal and the like: a cut-off tool call must not run.
        if response.stop_reason != "tool_use":
            return {"stop_reason": response.stop_reason, "answer": None}

        results = []
        for block in response.content:
            if block.type != "tool_use":
                continue
            if block.name == "submit_answer":
                step["calls"].append({"tool": block.name, "input": block.input})
                return {"stop_reason": "submitted", "answer": block.input}
            output = execute_tool(db_path, block.name, block.input)
            is_error = output.startswith("HATA:")
            if block.name == "run_sql" and is_error:
                sql_errors += 1
            step["calls"].append({
                "tool": block.name,
                "input": block.input,
                "output": output[:MAX_LOG_CHARS],
                "is_error": is_error,
            })
            results.append({
                "type": "tool_result",
                "tool_use_id": block.id,
                "content": output,
                "is_error": is_error,
            })
        # All results in one message.
        messages.append({"role": "user", "content": results})

        if sql_errors >= MAX_SQL_ERRORS:
            return {"stop_reason": "sql_errors", "answer": None}

    return {"stop_reason": "max_steps", "answer": None}
