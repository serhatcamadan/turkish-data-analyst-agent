"""Decide whether a result table answers a question as well as the expected one.

Tables are {"columns": [...], "rows": [[...], ...]} with JSON-compatible values.
Column names are ignored and the actual table may have extra columns.
"""

import math
from itertools import product

# Lets an average rounded to two decimals match the unrounded one.
ABS_TOLERANCE = 0.01
REL_TOLERANCE = 1e-9


def same_value(a, b) -> bool:
    if isinstance(a, float) and isinstance(b, (int, float)) or isinstance(b, float) and isinstance(a, int):
        return math.isclose(a, b, rel_tol=REL_TOLERANCE, abs_tol=ABS_TOLERANCE)
    return a == b


def same_row(a: list, b: list) -> bool:
    return all(same_value(x, y) for x, y in zip(a, b, strict=True))


def same_rows(expected: list, actual: list, order_matters: bool) -> bool:
    if len(expected) != len(actual):
        return False
    if order_matters:
        return all(same_row(e, a) for e, a in zip(expected, actual))

    remaining = list(actual)
    for row in expected:
        for index, candidate in enumerate(remaining):
            if same_row(row, candidate):
                del remaining[index]
                break
        else:
            return False
    return True


def matches(expected: dict, actual: dict, order_matters: bool) -> bool:
    expected_rows, actual_rows = expected["rows"], actual["rows"]
    if len(expected_rows) != len(actual_rows):
        return False

    # For each expected column, the actual columns holding the same values.
    candidates = [
        [
            j
            for j in range(len(actual["columns"]))
            if same_rows([[row[i]] for row in expected_rows], [[row[j]] for row in actual_rows], order_matters)
        ]
        for i in range(len(expected["columns"]))
    ]

    # Columns that match one by one must also line up row by row.
    return any(
        same_rows(expected_rows, [[row[j] for j in chosen] for row in actual_rows], order_matters)
        for chosen in product(*candidates)
        if len(set(chosen)) == len(chosen)
    )
