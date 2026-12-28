from eval.compare import matches


def table(*rows):
    width = len(rows[0]) if rows else 1
    return {"columns": [f"c{i}" for i in range(width)], "rows": [list(row) for row in rows]}


EXPECTED = table(("BORNOVA", 20), ("BUCA", 10))


def test_identical_tables_match():
    assert matches(EXPECTED, EXPECTED, order_matters=True)


def test_column_names_are_ignored():
    actual = {"columns": ["ilce", "toplam"], "rows": EXPECTED["rows"]}
    assert matches(EXPECTED, actual, order_matters=True)


def test_row_order_is_ignored_unless_it_matters():
    actual = table(("BUCA", 10), ("BORNOVA", 20))
    assert matches(EXPECTED, actual, order_matters=False)
    assert not matches(EXPECTED, actual, order_matters=True)


def test_extra_and_reordered_columns_are_accepted():
    actual = table((20, 2019, "BORNOVA"), (10, 2019, "BUCA"))
    assert matches(EXPECTED, actual, order_matters=True)


def test_missing_column_does_not_match():
    assert not matches(EXPECTED, table(("BORNOVA",), ("BUCA",)), order_matters=False)


def test_extra_or_missing_rows_do_not_match():
    assert not matches(EXPECTED, table(("BORNOVA", 20)), order_matters=False)
    assert not matches(EXPECTED, table(("BORNOVA", 20), ("BUCA", 10), ("GAZİEMİR", 5)), order_matters=False)


def test_duplicate_rows_are_counted():
    assert not matches(table((1,), (1,), (2,)), table((1,), (2,), (2,)), order_matters=False)


def test_values_swapped_between_rows_do_not_match():
    actual = table(("BORNOVA", 10), ("BUCA", 20))
    assert not matches(EXPECTED, actual, order_matters=False)


def test_one_actual_column_cannot_serve_two_expected_columns():
    assert not matches(table((5, 5)), table((5, 7)), order_matters=False)


def test_small_decimal_difference_is_accepted():
    assert matches(table((33.333333,)), table((33.33,)), order_matters=False)
    assert matches(table((30,)), table((30.0,)), order_matters=False)


def test_real_difference_is_rejected():
    assert not matches(table((33.333333,)), table((33.3,)), order_matters=False)
    assert not matches(table((227378705.0,)), table((227378706.0,)), order_matters=False)
    assert not matches(table((136716,)), table((136717,)), order_matters=False)


def test_nulls_only_match_nulls():
    assert matches(table((None,)), table((None,)), order_matters=False)
    assert not matches(table((None,)), table((0,)), order_matters=False)
