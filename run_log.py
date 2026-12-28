"""One JSON line per question run, under runs/<dataset>/.

Logs of a test set hold its questions: the rule for test.jsonl applies to
runs/test/ and runs/test_v2/ too.
"""

import json
from datetime import datetime, timezone
from pathlib import Path

RUNS_DIR = Path(__file__).parent / "runs"


def new_log(dataset: str, system: str, runs_dir: Path = RUNS_DIR) -> Path:
    """Return the path of a new log file for one measurement."""
    folder = runs_dir / dataset
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return folder / f"{system}-{stamp}.jsonl"


def append_record(path: Path, record: dict) -> None:
    """Written at once, so that a crash does not lose answers already paid for."""
    line = {"recorded_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), **record}
    with path.open("a", encoding="utf-8") as file:
        file.write(json.dumps(line, ensure_ascii=False) + "\n")
