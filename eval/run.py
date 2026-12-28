"""Measure a system on a question file. This calls the API and costs money.

    uv run python -m eval.run --system single --dataset dev
    uv run python -m eval.run --system agent --dataset dev
    uv run python -m eval.run --system single --dataset test --repeats 3
    uv run python -m eval.run --system single --dataset test_v2 --repeats 3

A dev run prints every answer, and the agent's tool calls. A test run prints only ids and scores, so its
output can be shared without revealing the test set.
"""

import argparse
import json
import os
import sys
import time
from collections import Counter
from pathlib import Path

import anthropic
from dotenv import load_dotenv

from agent.answer import ask as ask_agent
from agent.definitions import TOOL_DEFINITIONS
from agent.loop import MAX_STEPS, MAX_TOTAL_TOKENS
from agent.prompt import agent_prompt
from config import EFFORT, EVAL_TODAY, MAX_TOKENS, MODEL
from eval.build_answers import DB_PATH, EVAL_DIR, read_records
from eval.compare import matches
from llm import cost_usd, is_retryable
from prompts import schema_text, single_call_prompt
from run_log import append_record, new_log
from single_call import ask

RESULTS_DIR = EVAL_DIR.parent / "results"
# The agent's name changes with each measured version; earlier results stay.
RESULT_NAMES = {"single": "single_call", "agent": "agent_v2"}
# Test sets and what their result file name ends with. Only dev has none.
RESULT_SUFFIXES = {"test": "", "test_v2": "_v2"}

# A guess for the estimate only; the real counts are recorded per call.
ASSUMED_OUTPUT_TOKENS = 1_000
ASSUMED_AGENT_CALLS = 5  # model calls per question

# Rounds of our own, on top of the retries the SDK already makes.
ATTEMPTS = 3
RETRY_WAIT_SECONDS = 30


def is_correct(question: dict, record: dict) -> bool:
    if record["failure"] or record["status"] != question["expected_status"]:
        return False
    if question["expected_status"] != "answer":
        return True
    result = record["result"]
    return not result["truncated"] and matches(question["expected"], result, question["order_matters"])


def steps_cost(attempts: list[list[dict]]) -> float:
    """What the model calls of these attempts cost."""
    steps = [step for attempt in attempts for step in attempt]
    return cost_usd(sum(step["input_tokens"] for step in steps),
                    sum(step["output_tokens"] for step in steps))


def ask_with_retry(client, text: str, system_prompt: str, db_path: Path,
                   system: str = "single", lost: list | None = None) -> dict:
    """Run the question again after a connection, server or rate limit error.

    The agent may have paid for some calls before the error. Their steps are
    collected in `lost`, one list per attempt that did not end in a record.
    """
    lost = [] if lost is None else lost
    for attempt in range(1, ATTEMPTS + 1):
        steps = []
        lost.append(steps)
        try:
            if system == "agent":
                record = ask_agent(client, text, system_prompt, db_path, steps)
            else:
                record = ask(client, text, system_prompt, db_path)
            lost.pop()
            return record | {"attempts": attempt, "lost_cost_usd": steps_cost(lost)}
        except Exception as error:
            if not is_retryable(error) or attempt == ATTEMPTS:
                raise
            print(f"  {type(error).__name__}, again in {RETRY_WAIT_SECONDS}s")
            time.sleep(RETRY_WAIT_SECONDS)


def measure(client, questions: list[dict], system_prompt: str, db_path: Path,
            log_path: Path, repeats: int, show: bool, system: str = "single") -> list[list[dict]]:
    """Return one list of scored records per repeat."""
    runs = []
    for repeat in range(1, repeats + 1):
        print(f"\nRun {repeat} of {repeats}")
        records = []
        for question in questions:
            lost = []
            try:
                record = ask_with_retry(client, question["question"], system_prompt, db_path,
                                        system, lost)
            except BaseException:
                # Stopped for good: what was spent on this question is still logged.
                if any(lost):
                    append_record(log_path, {"id": question["id"], "repeat": repeat, "aborted": True,
                                             "lost_cost_usd": steps_cost(lost), "lost_steps": lost})
                raise
            record |= {
                "id": question["id"],
                "category": question["category"],
                "expected_status": question["expected_status"],
                "repeat": repeat,
                "today": EVAL_TODAY.isoformat(),
                "correct": is_correct(question, record),
            }
            append_record(log_path, record)
            records.append(record)

            print(f"{question['id']}: {'ok' if record['correct'] else 'WRONG'}")
            if show:
                print(f"  {question['question']}")
                print(f"  status: {record['status']} (expected {question['expected_status']})")
                print(f"  reason: {record['reason']}")
                print(f"  sql: {record['sql']}")
                for step in record.get("steps", []):
                    for call in step["calls"]:
                        print(f"  step {step['step']}: {call['tool']} {call['input']}")
                        if call.get("is_error"):
                            print(f"    {call['output']}")
                if "steps" in record:
                    print(f"  stopped: {record['stop_reason']}, "
                          f"{record['input_tokens']}+{record['output_tokens']} tokens, {record['seconds']}s")
                if record["result"]:
                    print(f"  rows: {record['result']['rows'][:5]}")
                if record["failure"]:
                    print(f"  failure: {record['failure']}")
        runs.append(records)
    return runs


def summarize_run(records: list[dict]) -> dict:
    total = Counter(record["category"] for record in records)
    correct = Counter(record["category"] for record in records if record["correct"])
    return {
        "correct": sum(correct.values()),
        "total": len(records),
        "by_category": {name: {"correct": correct[name], "total": total[name]} for name in total},
        # Said the data is missing although it is there.
        "wrong_refusals": sum(
            record["status"] == "not_in_data" and record["expected_status"] != "not_in_data"
            for record in records
        ),
        "failures": sum(bool(record["failure"]) for record in records),
        "model_calls": sum(len(record["steps"]) if "steps" in record else 1 for record in records),
        "stop_reasons": dict(Counter(record["stop_reason"] for record in records)),
        # Spent on attempts that an API error cut off; not part of cost_usd.
        "lost_cost_usd": round(sum(record.get("lost_cost_usd", 0) for record in records), 6),
        "input_tokens": sum(record["input_tokens"] for record in records),
        "output_tokens": sum(record["output_tokens"] for record in records),
        "cost_usd": round(sum(record["cost_usd"] for record in records), 6),
        "mean_seconds": round(sum(record["seconds"] for record in records) / len(records), 2),
    }


def summarize(system: str, dataset: str, runs: list[list[dict]]) -> dict:
    """The committed result: no question text and no SQL."""
    summaries = [summarize_run(records) for records in runs]
    scores = [summary["correct"] for summary in summaries]
    return {
        "system": system,
        "dataset": dataset,
        "model": MODEL,
        "effort": EFFORT,
        "today": EVAL_TODAY.isoformat(),
        "questions": len(runs[0]),
        "correct": {"mean": round(sum(scores) / len(scores), 2), "min": min(scores), "max": max(scores)},
        "cost_usd": round(sum(summary["cost_usd"] for summary in summaries), 6),
        "lost_cost_usd": round(sum(summary["lost_cost_usd"] for summary in summaries), 6),
        "runs": summaries,
        "by_question": {
            first["id"]: {
                "category": first["category"],
                "correct": [records[i]["correct"] for records in runs],
                "status": [records[i]["status"] for records in runs],
            }
            for i, first in enumerate(runs[0])
        },
    }


def print_summary(summary: dict) -> None:
    for number, run in enumerate(summary["runs"], start=1):
        print(f"\nRun {number}: {run['correct']} of {run['total']} correct, "
              f"{run['wrong_refusals']} wrong refusals, {run['failures']} failures, "
              f"${run['cost_usd']:.4f}, {run['mean_seconds']}s per question")
        for name, counts in run["by_category"].items():
            print(f"  {name}: {counts['correct']} of {counts['total']}")
    correct = summary["correct"]
    print(f"\nCorrect: mean {correct['mean']}, range {correct['min']}–{correct['max']} "
          f"of {summary['questions']}. Total cost ${summary['cost_usd']:.4f}")


def confirm(system: str, questions: int, system_prompt: str, db_path: Path) -> bool:
    """Show what the run will cost. `questions` counts every repeat."""
    # Turkish text runs at roughly two characters per token.
    if system == "agent":
        # The table descriptions are not in the prompt, but the tool results add them.
        context = system_prompt + json.dumps(TOOL_DEFINITIONS, ensure_ascii=False) + schema_text(db_path)
        input_tokens = len(context) // 2
        estimate = questions * ASSUMED_AGENT_CALLS * cost_usd(input_tokens, ASSUMED_OUTPUT_TOKENS)
        # The token budget, all at the output price, plus one last call past it.
        worst = questions * (cost_usd(0, MAX_TOTAL_TOKENS) + cost_usd(input_tokens, MAX_TOKENS))
        print(f"{questions} questions to {MODEL}, about {questions * ASSUMED_AGENT_CALLS} calls "
              f"(at most {questions * MAX_STEPS}). Estimated cost ${estimate:.3f}, "
              f"at most about ${worst:.2f} if every question uses its whole token budget.")
    else:
        input_tokens = len(system_prompt) // 2
        estimate = questions * cost_usd(input_tokens, ASSUMED_OUTPUT_TOKENS)
        worst = questions * cost_usd(input_tokens, MAX_TOKENS)
        print(f"{questions} calls to {MODEL}. Estimated cost ${estimate:.3f}, "
              f"at most about ${worst:.2f} if every answer hits max_tokens.")
    return input("Run? [y/N] ").strip().lower() == "y"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--system", choices=RESULT_NAMES, required=True)
    parser.add_argument("--dataset", choices=["dev", *RESULT_SUFFIXES], required=True)
    parser.add_argument("--repeats", type=int, default=1)
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("--repeats must be at least 1")

    frozen = args.dataset in RESULT_SUFFIXES
    result_path = RESULTS_DIR / f"{RESULT_NAMES[args.system]}{RESULT_SUFFIXES.get(args.dataset, '')}.json"
    # Checked before any money is spent.
    if frozen and result_path.exists():
        sys.exit(f"{result_path} already exists. A test result is frozen; it is not overwritten.")
    if not DB_PATH.exists():
        sys.exit(f"{DB_PATH} is missing: uv run python -m data.build_db")
    questions = read_records(EVAL_DIR / f"{args.dataset}.jsonl")
    if any("expected" not in question for question in questions):
        sys.exit(f"Run first: uv run python -m eval.build_answers {args.dataset}")

    if args.system == "agent":
        system_prompt = agent_prompt(EVAL_TODAY)
    else:
        system_prompt = single_call_prompt(EVAL_TODAY, DB_PATH)
    if not confirm(args.system, len(questions) * args.repeats, system_prompt, DB_PATH):
        sys.exit("Nothing was run.")

    # override=True: the key in .env wins over one already exported in the shell.
    load_dotenv(override=True)
    if not os.environ.get("ANTHROPIC_API_KEY"):
        sys.exit("ANTHROPIC_API_KEY is missing from .env")

    log_path = new_log(args.dataset, args.system)
    print(f"Log: {log_path}")
    runs = measure(anthropic.Anthropic(), questions, system_prompt, DB_PATH,
                   log_path, args.repeats, show=args.dataset == "dev", system=args.system)
    summary = summarize(args.system, args.dataset, runs)
    print_summary(summary)

    if frozen:
        result_path.parent.mkdir(exist_ok=True)
        result_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Saved: {result_path}")


if __name__ == "__main__":
    main()
