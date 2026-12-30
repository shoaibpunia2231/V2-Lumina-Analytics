"""Repair of junk rows and of numbers and dates that were read as text."""
import pandas as pd
import pytest

from app.services.value_repair import ambiguous_dates, junk_rows, repair_types, text_to_date, text_to_number


def text(*values):
    return pd.Series(list(values))


def test_numbers_with_signs_symbols_and_separators():
    repair = text_to_number(text("$1,250.50", "($12)", "-$3", ".5", "1e3", " 7 "))
    assert repair.values.tolist() == [1250.5, -12, -3, 0.5, 1000, 7]
    assert text_to_number(text("10%", "12.5%")).values.tolist() == [10, 12.5]
    assert text_to_number(text("1", "2")).values.dtype == "int64"


@pytest.mark.parametrize("values", [
    ("007", "008", "101"),              # codes
    ("12345678901234567", "1"),         # long identifiers
    ("$5", "€5"),                       # two currencies
    ("10%", "0.1"),                     # percentages next to plain numbers
    ("1,5", "2,5"),                     # decimal comma: unclear
    ("a", "b", "1"),
    ("555-1234", "555-9876"),
])
def test_unclear_columns_stay_text(values):
    assert text_to_number(text(*values)) is None


def test_unreadable_values_are_counted_and_limited():
    repair = text_to_number(text(*map(str, range(1, 39)), "broken", "N/A", None))
    assert (repair.unreadable, repair.placeholders) == (1, 1) and repair.values.isna().sum() == 3
    assert text_to_number(text("1", "2", "3", "broken")) is None


def test_day_and_month_order_comes_from_the_data():
    assert text_to_date(text("3/1/2021", "25/2/2021")).values.tolist() == [pd.Timestamp("2021-01-03"), pd.Timestamp("2021-02-25")]
    assert text_to_date(text("3/1/2021", "2/25/2021")).values.tolist() == [pd.Timestamp("2021-03-01"), pd.Timestamp("2021-02-25")]
    unclear = text("3/1/2021", "4/2/2021")
    assert text_to_date(unclear) is None and ambiguous_dates(unclear)
    assert text_to_date(text("25/2/2021", "2/25/2021")) is None


def test_other_date_forms():
    assert text_to_date(text("2021/3/4", "2021/12/25")).values.tolist() == [pd.Timestamp("2021-03-04"), pd.Timestamp("2021-12-25")]
    assert text_to_date(text("4 Mar 2021", "Dec 25, 2021")).values.tolist() == [pd.Timestamp("2021-03-04"), pd.Timestamp("2021-12-25")]
    assert text_to_date(text("25/2/2021 9:30")).values.tolist() == [pd.Timestamp("2021-02-25 09:30")]
    assert text_to_date(text("May", "June")) is None


def test_junk_rows_are_found_and_real_rows_kept():
    df = pd.DataFrame({"Kind": ["x", "a", "Kind", "b"], "Unit Price": ["x", "1", "unit price", "2"], "Count": ["x", "3", "COUNT", "4"]})
    assert junk_rows(df).tolist() == [True, False, True, False]
    fixed, changed = repair_types(df)
    assert changed == ["Unit Price", "Count"] and fixed["Count"].tolist() == [3, 4]
    # The same answer to every question is a normal survey row.
    survey = pd.DataFrame({"q1": ["yes", "no"], "q2": ["yes", "yes"], "q3": ["yes", "no"]})
    assert not junk_rows(survey).any()
