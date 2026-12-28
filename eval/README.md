# Evaluation questions

- `dev.jsonl`: 6 questions for trying things out during development.
- `test.jsonl`: 30 questions, used only for measuring. Do not open it while
  working on prompts, tools or schema text.
- `test_v2.jsonl`: 30 harder questions, written after the single call scored
  29.67 of 30 on `test.jsonl` and before the agent existed. The same rules apply
  to it and to `runs/test_v2/`.

One JSON object per line:

| Field | Value |
|---|---|
| `id` | `dev-01` … `test-30` |
| `category` | `single_table` (8), `group_sort` (8), `two_table` (6), `ambiguous` (4), `not_in_data` (4) |
| `question` | The question in Turkish, as a user would ask it, without column names |
| `expected_status` | `answer`, `not_in_data` or `scope_warning` |
| `sql` | The hand-written query for `answer`, otherwise `null` |
| `order_matters` | `true` only if the question asks for a ranking or order |

The numbers in brackets are the required counts in `test.jsonl`.

Format example (not one to reuse):

```json
{"id": "dev-01", "category": "single_table", "question": "Verilerde kaç ilçe var?", "expected_status": "answer", "sql": "SELECT count(DISTINCT ilce) FROM tuketim", "order_matters": false}
```

`uv run python -m eval.build_answers dev` checks a file, runs every query and adds
the result to each record as `expected`.

Questions are answered as of the fixed date `EVAL_TODAY` in `config.py`.

## Ambiguity rules

- Spelling without Turkish characters means the real name: "karsiyaka" is
  Karşıyaka.
- "Geçen sene" is the year of the fixed date minus one.
- If the year asked about is not in the data, the answer has to say so. Picking
  another year silently is wrong.
- If the two sides of a comparison or ratio cover different periods, areas or
  measures, the status is `scope_warning`, even if a shared part could be lined up.

## Scoring

- `answer`: the result tables are compared (`compare.py`), not the SQL text.
  Column names and extra columns are ignored, row order counts only when
  `order_matters` is `true`, and decimals may differ by 0.01.
- `not_in_data` and `scope_warning`: scored by status.
- Answering `not_in_data` when the data does hold the answer is an error.

`uv run python -m eval.verify_answers` recomputes 12 test answers from the raw
files without SQL. That script describes test questions, so the rule for
`test.jsonl` applies to it too.

Every run is logged in `runs/<dataset>/`, one JSON line per question. Logs of the
test set hold its questions, so the same rule applies to `runs/test/`.
