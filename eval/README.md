# Evaluation questions

- `dev.jsonl`: 5 questions for trying things out during development.
- `test.jsonl`: 30 questions, used only for measuring. Do not open it while
  working on prompts, tools or schema text.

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
