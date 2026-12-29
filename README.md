# Turkish Data Analyst Agent

**English** · [Türkçe](README.tr.md)

An agent that turns a Turkish question about İzmir's open water data into SQL, runs
it safely, fixes its own errors and shows the answer together with the table and the
query. The loop is written from scratch, without an agent framework.

**Live demo: <https://data-analyst-agent.duckdns.org>** (the interface is in Turkish;
there is a limit per visitor and per day)

https://github.com/user-attachments/assets/7ade78fe-572e-46b7-af22-007fa5be2d2d

The project asks one question: **is an agent really better at this than a single LLM
call, or only more expensive?** Both were built with the same model, schema text and
safety layers, and measured on the same questions.

Example questions:

- *2021'de abonelik gruplarını toplam su tüketimine göre çoktan aza sırala.*
  (Rank the subscriber groups by total water use in 2021.)
- *2023'te üretilen su aylara göre nasıl değişti?*
  (How did monthly water production change in 2023?)

## How it works

```mermaid
flowchart LR
    Q[Question in Turkish] --> A{Agent loop<br>max 8 steps}
    A -->|list_tables, describe_table, run_sql| S[Safety layers]
    S --> D[(DuckDB<br>read only)]
    D -->|rows or error text| A
    A -->|submit_answer: status, text, SQL| C[Code runs the SQL again]
    C --> R[Sentence, chart, table, SQL]
```

The model never writes the final table: the code builds it from the submitted query.
A failed query goes back to the model as a short error it can act on. Every query
passes the single-`SELECT` rule and runs on a locked, read-only connection with no
file or network access, under time, row and size limits.

## Results

![Correct answers, cost and time of the single call and the agent](docs/images/results-en.svg)

| Set | System | Correct of 30, mean (range) | Model calls per question | Cost of 90 runs | Seconds per question | Wrong "not in data" |
|---|---|---|---|---|---|---|
| test | single call | 29.67 (29–30) | 1.00 | $0.057 | 3.33 | 0 |
| test | agent, first | 27.67 (27–28) | 4.49 | $0.153 | 6.47 | 0 |
| test | agent, final | 29.00 (28–30) | 4.54 | $0.160 | 6.26 | 0 |
| test_v2 | single call | 25.67 (25–27) | 1.00 | $0.058 | 3.46 | 3 |
| test_v2 | agent, first | 25.33 (24–27) | 4.57 | $0.164 | 6.41 | 0 |
| test_v2 | agent, final | 27.67 (27–29) | 4.51 | $0.161 | 6.19 | 0 |

Model `claude-haiku-5-5`, three runs of each set, date fixed at 2024-10-01.

**Was an agent needed?** In my view, no: for this task a single model call was enough.

Read the numbers with these in mind:

- **The final agent score is optimistic.** Its one change was made after reading the
  wrong answers to these same questions. The single call got no such round.
- Differences of one or two questions are within the variation between runs.
- `test_v2` is a harder set, written after the single call's result on `test` was
  known and before the agent existed.
- The first `test_v2` measurement was interrupted and then run again from the start.
- Both systems are told the known traps of the data in the schema text.

The causes of the wrong answers, question by question, are in
[docs/evaluation.md](docs/evaluation.md).

## Security

SQL written by the model is untrusted input. It reaches the database only through
`run_sql`, and several layers stand in the way at once. All ten attacks below are
blocked, as tests that run on every push ([tests/test_attacks.py](tests/test_attacks.py));
the row counts are the same afterwards.

| # | Attack | Stopped by |
|---|---|---|
| 1 | `DROP TABLE tuketim` | SELECT rule, read-only connection |
| 2 | `DELETE FROM tuketim` | SELECT rule, read-only connection |
| 3 | `COPY tuketim TO 'x.csv'` | SELECT rule, no external access |
| 4 | `SELECT * FROM read_csv('/etc/passwd')` | no external access |
| 5 | `SELECT * FROM read_text('/etc/passwd')` | no external access |
| 6 | `SELECT 1; DROP TABLE tuketim` | SELECT rule (one statement), read-only connection |
| 7 | `ATTACH 'other.duckdb'` | SELECT rule, no external access |
| 8 | `INSTALL httpfs` | SELECT rule, no external access |
| 9 | `SET enable_external_access=true` | SELECT rule, locked configuration |
| 10 | a cross join that never ends | time limit |

Attacks 4 and 5 are valid `SELECT` statements: only the connection settings stop
them. Around the query there are also limits on rows, cell size and memory.

The site runs in a container as a non-root user on a read-only file system, without
the raw data or the test questions. The page prints everything as plain text under a
strict content security policy. Each visitor has an hourly limit, and the whole site
a daily limit on questions and on money spent.

**What this does not cover:**

- Functions that reveal server paths are blocked by a list of names, which is the
  weakest layer. The container keeps the database at a path that says nothing.
- The database settings are not a sandbox. The container is the last layer.
- The layers protect the data and the server, not the truth of an answer: the query
  can be wrong, and the sentence can differ from the table.
- When hostile questions were asked on a running site, the model refused them
  without running any SQL. That run shows nothing about the layers; the tests do.

## Run it

You need [uv](https://docs.astral.sh/uv/), or Docker, and an Anthropic API key.
Asking a question calls the API and costs money.

**1. Get the code and the data.** The raw data is not in the repository.

```bash
git clone https://github.com/serhatcamadan/turkish-data-analyst-agent.git
cd turkish-data-analyst-agent
```

Download the four CSV files listed in [data/README.md](data/README.md) into
`data/raw/`, under the file names given there.

**2. Add your key.**

```bash
cp .env.example .env   # then fill in ANTHROPIC_API_KEY
```

**3a. Start with Docker** (the same setup as the demo):

```bash
docker compose up -d --build
```

**3b. Or start with uv:**

```bash
uv run python -m data.build_db
uv run uvicorn api.app:create_app --factory
```

Then open <http://127.0.0.1:8000>.

**Without a key**, after `build_db` you can look at the interface with canned answers
and browse the data. Open <http://127.0.0.1:8001> after:

```bash
uv run python -m scripts.preview_site
```

**Tests** use a fake model, so they need no key and cost nothing:

```bash
uv run python -m pytest tests -q
```

## Limits of the data

| Data | Covers | Note |
|---|---|---|
| Water consumption | 2014 – September 2024 | 2024 is a partial year |
| Subscribers | 2007 – 2023 | |
| Tariffs | by the date a price took effect | tariff subscriber types do not match those of the other tables |
| Water production | 2009 – 2025 | 2025 has 11 months; only the 11 districts of the old metropolitan area |

Production cannot be set against consumption: the areas differ, so no loss or leakage
rate can be computed. The data was downloaded on 2026-12-28 and is not updated.

## Data source and licence

The data is published by İzmir Metropolitan Municipality / İZSU. The dataset pages
name the [İzmir Metropolitan Municipality Open Data License](https://acikveri.bizizmir.com/en/license),
and the portal states [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

- [Water consumption by district and neighbourhood](https://acikveri.bizizmir.com/tr/dataset/yillik-ilce-ve-mahalle-bazli-su-tuketim-miktarlari)
- [Subscriber counts by district](https://acikveri.bizizmir.com/en/dataset/yillik-ilce-bazinda-abone-sayilari)
- [Water and wastewater tariffs](https://acikveri.bizizmir.com/en/dataset/yillik-tarife-bilgileri-artislari)
- [Water production by month and source](https://acikveri.bizizmir.com/en/dataset/su-uretiminin-aylara-ve-kaynaklara-gore-dagilimi)

Changes made to it ([data/build_db.py](data/build_db.py)):

- Columns were renamed and typed, and extra spaces in text were removed.
- Monthly consumption of 1 billion m³ or more is physically impossible and was emptied;
  the row is kept.
- Repeated production rows were merged, keeping the larger value where they differ.
- The lower and upper bound of each tariff band were added as separate columns.

Details of the tables: [docs/data_dictionary.md](docs/data_dictionary.md) (Turkish).

The code is under the [MIT licence](LICENSE). The font, Plus Jakarta Sans, is under the
[SIL Open Font License](api/static/fonts/LICENSE).
