"""Recompute some test answers from the raw CSV files without SQL.

A second, independent path to the answer key: it shares neither the database nor
the queries with build_answers. Prints only ids and whether the answers agree.

    uv run python -m eval.verify_answers
"""

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

from data.raw_files import FILES, RAW_DIR
from eval.compare import matches

TEST_PATH = Path(__file__).parent / "test.jsonl"


def read(table: str) -> list[dict]:
    with open(RAW_DIR / FILES[table], encoding="utf-8-sig", newline="") as file:
        return [
            {key: " ".join(value.split()) for key, value in row.items()}
            for row in csv.DictReader(file, delimiter=";")
        ]


def totals(rows, column: str, key, **wanted) -> dict:
    """Sum a column per key over the rows whose fields are among the wanted values."""
    result = defaultdict(float)
    for row in rows:
        if all(row[field] in values for field, values in wanted.items()):
            value = float(row[column] or 0)
            if value < 1e9:  # physically impossible consumption values
                result[key(row)] += value
    return result


def total(rows, column: str, **wanted) -> float:
    return totals(rows, column, lambda row: None, **wanted)[None]


def top(values: dict, count: int) -> list[list]:
    return [[k, v] for k, v in sorted(values.items(), key=lambda item: -item[1])[:count]]


def compute() -> dict[str, list[list]]:
    use = [row for row in read("tuketim") if row["ABONELIK_TURU"] == "Su"]
    subs = read("abone")
    tariffs = read("tarife")

    # A repeated month and source counts once, with its larger value.
    monthly = {}
    for row in read("uretim"):
        key = (row["YIL"], row["AY"], row["URETIM_KAYNAGI"])
        monthly[key] = max(monthly.get(key, 0.0), float(row["URETIM_MIKTARI"]))
    production = [
        {"YIL": year, "AY": month, "SOURCE": source, "M3": str(m3)}
        for (year, month, source), m3 in monthly.items()
    ]

    def subscribers(**wanted):
        return total(subs, "ABONE_SAYISI", **wanted)

    def consumption(**wanted):
        return total(use, "ORTALAMA_TUKETIM", **wanted)

    def change(rows, column, **wanted):
        old = total(rows, column, YIL={"2014"}, **wanted)
        new = total(rows, column, YIL={"2023"}, **wanted)
        return round(100 * (new - old) / old, 1)

    home, work = {"KONUT"}, {"İŞYERİ"}
    by_district = lambda row: row["ILCE"]
    subs_2022 = totals(subs, "ABONE_SAYISI", lambda r: r["ILCE_ADI"], YIL={"2022"}, ABONE_TIPI_ADI=home)
    use_2022 = totals(use, "ORTALAMA_TUKETIM", by_district, YIL={"2022"}, ABONE_TIPI=home)
    per_subscriber = {d: use_2022[d] / subs_2022[d] for d in use_2022 if subs_2022.get(d)}
    subs_2023 = totals(subs, "ABONE_SAYISI", lambda r: r["ILCE_ADI"], YIL={"2023"}, ABONE_TIPI_ADI=home)
    large = {d for d, count in subs_2023.items() if count > 100_000}

    return {
        "test-01": [[total(production, "M3", YIL={"2016"}, SOURCE={"Halkapınar Kuyuları"})]],
        "test-02": [[subscribers(YIL={"2023"}, ILCE_ADI={"ÖDEMİŞ"})]],
        "test-03": [[consumption(YIL={"2022"}, AY={"7"}, ILCE={"ÇEŞME"}, ABONELIK_GRUBU={"Konut"})]],
        "test-04": [[max(float(r["SU_FIYATI"]) for r in tariffs if r["ABONE_TIPI"] == "KONUT ABONELERİ")]],
        "test-09": top(totals(production, "M3", lambda r: r["SOURCE"], YIL={"2020"}), 5),
        "test-11": top(
            totals(use, "ORTALAMA_TUKETIM", lambda r: r["MAHALLE"],
                   YIL={"2022"}, ILCE={"KARABAĞLAR"}, ABONE_TIPI=home),
            3,
        ),
        "test-15": top(
            totals(use, "ORTALAMA_TUKETIM", by_district, YIL={"2022"}, ABONELIK_GRUBU={"Sulama"}), 5
        ),
        "test-17": [[
            subscribers(YIL={"2022"}, ILCE_ADI={"BUCA"}, ABONE_TIPI_ADI=home),
            consumption(YIL={"2022"}, ILCE={"BUCA"}, ABONE_TIPI=home),
        ]],
        "test-18": [[d, round(v, 1)] for d, v in top(per_subscriber, 3)],
        "test-19": [[
            change(subs, "ABONE_SAYISI", ILCE_ADI={"URLA"}, ABONE_TIPI_ADI=home),
            change(use, "ORTALAMA_TUKETIM", ILCE={"URLA"}, ABONE_TIPI=home),
        ]],
        "test-20": [[consumption(YIL={"2023"}, ABONE_TIPI=home, ILCE=large)]],
        "test-21": [
            [
                district,
                subscribers(YIL={"2023"}, ILCE_ADI={district}, ABONE_TIPI_ADI=work),
                consumption(YIL={"2023"}, ILCE={district}, ABONE_TIPI=work),
            ]
            for district in ("KONAK", "BORNOVA")
        ],
    }


def main() -> None:
    records = [json.loads(line) for line in TEST_PATH.read_text(encoding="utf-8").splitlines() if line]
    by_id = {record["id"]: record for record in records}
    answers = compute()
    failed = 0
    for record_id, rows in answers.items():
        actual = {"columns": list(range(len(rows[0]))), "rows": rows}
        record = by_id[record_id]
        agrees = matches(record["expected"], actual, record["order_matters"])
        failed += not agrees
        print(f"{record_id}: {'agrees' if agrees else 'DIFFERS'}")
    print(f"\n{len(answers) - failed} of {len(answers)} agree")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
