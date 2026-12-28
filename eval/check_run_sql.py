"""Check that the safety layers let every query of the answer key through.

Prints only ids, so the output can be shared without revealing the test set.

    uv run python -m eval.check_run_sql
"""

import json
import sys

from eval.build_answers import DB_PATH, EVAL_DIR, TARGETS, read_records
from eval.compare import matches
from safety.connection import connect_readonly
from safety.execute import execute


def main() -> None:
    checked = failed = 0
    with connect_readonly(DB_PATH) as con:
        for name in TARGETS:
            for record in read_records(EVAL_DIR / f"{name}.jsonl"):
                if not record["sql"]:
                    continue
                checked += 1
                try:
                    result = execute(con, record["sql"])
                    # Through JSON, as the stored expected result went.
                    result = json.loads(json.dumps(result))
                    ok = not result["truncated"] and matches(
                        record["expected"], result, record["order_matters"]
                    )
                    problem = "different or cut result"
                except Exception as error:
                    ok, problem = False, type(error).__name__
                if not ok:
                    failed += 1
                    print(f"{name} {record['id']}: FAILED {problem}")
    print(f"{checked - failed} of {checked} queries give the expected result")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
