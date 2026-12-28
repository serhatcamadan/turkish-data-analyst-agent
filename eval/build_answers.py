"""Check a question file, run its SQL and store the expected results in it.

    uv run python -m eval.build_answers dev
    uv run python -m eval.build_answers test
    uv run python -m eval.build_answers test_v2

Only ids, row counts and errors are printed, so the output of a test run can be
shared without revealing the test set. --show also prints questions and results.
"""

import argparse
import json
import sys
from collections import Counter
from datetime import date
from decimal import Decimal
from pathlib import Path

import duckdb

EVAL_DIR = Path(__file__).parent
DB_PATH = EVAL_DIR.parent / "data" / "su.duckdb"

FIELDS = ["id", "category", "question", "expected_status", "sql", "order_matters"]
STATUSES = {"answer", "not_in_data", "scope_warning"}
# Number of questions per category that each file must end up with.
TEST_TARGETS = {"single_table": 8, "group_sort": 8, "two_table": 6, "ambiguous": 4, "not_in_data": 4}
TARGETS = {"dev": None, "test": TEST_TARGETS, "test_v2": TEST_TARGETS}
CATEGORIES = set(TEST_TARGETS)
SIZES = {"dev": 6, "test": 30, "test_v2": 30}


def read_records(path: Path) -> list[dict]:
    records = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError as error:
            sys.exit(f"{path.name} line {number} is not valid JSON: {error.msg}")
    return records


def check_record(record: dict) -> str | None:
    """Return what is wrong with the record, or None."""
    missing = [field for field in FIELDS if field not in record]
    if missing:
        return f"missing fields: {', '.join(missing)}"
    if record["category"] not in CATEGORIES:
        return f"category must be one of {', '.join(sorted(CATEGORIES))}"
    if record["expected_status"] not in STATUSES:
        return f"expected_status must be one of {', '.join(sorted(STATUSES))}"
    if record["category"] == "not_in_data" and record["expected_status"] != "not_in_data":
        return "category not_in_data needs expected_status not_in_data"
    if record["expected_status"] == "answer" and not record["sql"]:
        return "expected_status answer needs sql"
    if record["expected_status"] != "answer" and record["sql"]:
        return "only expected_status answer may have sql; use null"
    if not isinstance(record["order_matters"], bool):
        return "order_matters must be true or false"
    return None


def to_json_value(value):
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, date):
        return value.isoformat()
    return value


def run_sql(con: duckdb.DuckDBPyConnection, sql: str) -> dict:
    cursor = con.execute(sql)
    return {
        "columns": [column[0] for column in cursor.description],
        "rows": [[to_json_value(value) for value in row] for row in cursor.fetchall()],
    }


def normalize(question: str) -> str:
    return " ".join(question.casefold().split()).rstrip("?.! ")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("name", choices=TARGETS)
    parser.add_argument("--show", action="store_true", help="print questions and results")
    args = parser.parse_args()

    path = EVAL_DIR / f"{args.name}.jsonl"
    if not path.exists():
        sys.exit(f"{path} does not exist yet")
    records = read_records(path)
    # A question may appear in only one of the files.
    other_questions = {}
    for name in TARGETS:
        other_path = EVAL_DIR / f"{name}.jsonl"
        if name != args.name and other_path.exists():
            for r in read_records(other_path):
                if "question" in r:
                    other_questions[normalize(r["question"])] = f"{r.get('id')} in {name}"

    con = duckdb.connect(str(DB_PATH), read_only=True)
    errors = 0
    ids = Counter(record.get("id") for record in records)
    questions = Counter(normalize(record.get("question", "")) for record in records)

    for record in records:
        record_id = record.get("id", "(no id)")
        problem = check_record(record)
        if not problem and ids[record_id] > 1:
            problem = "id is used more than once"
        if not problem and questions[normalize(record["question"])] > 1:
            problem = "question is repeated in this file"
        if not problem and normalize(record["question"]) in other_questions:
            problem = f"same question as {other_questions[normalize(record['question'])]}"

        result = None
        if not problem and record["sql"]:
            try:
                result = run_sql(con, record["sql"])
            except duckdb.Error as error:
                # The first line only: the rest quotes the SQL.
                problem = str(error).splitlines()[0]
            else:
                if not result["rows"]:
                    problem = "sql returned no rows"
                # A filter that matches nothing still gives sum() one NULL row.
                elif len(result["rows"]) == 1 and None in result["rows"][0]:
                    problem = "sql returned NULL, check the filters"

        if problem:
            errors += 1
            record.pop("expected", None)
            print(f"{record_id}: ERROR {problem}")
            continue

        record["expected"] = result
        summary = f"{len(result['rows'])} rows" if result else record["expected_status"]
        print(f"{record_id}: ok, {summary}")
        if args.show:
            print(f"  {record['question']}")
            for row in (result["rows"][:20] if result else []):
                print(f"    {row}")

    path.write_text(
        "".join(json.dumps(record, ensure_ascii=False) + "\n" for record in records),
        encoding="utf-8",
    )

    counts = Counter(record.get("category") for record in records)
    print(f"\n{len(records)} of {SIZES[args.name]} questions, {errors} with errors")
    for category, target in (TARGETS[args.name] or {}).items():
        print(f"  {category}: {counts[category]} of {target}")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
