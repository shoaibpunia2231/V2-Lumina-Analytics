"""
Repairs for files whose columns were read as text: junk rows, numbers and dates kept as text.

One stray row turns every column of a CSV file into text. These helpers find such rows and give
the columns their real type back. They never change the stored file, they leave a column alone
when its meaning is unclear, and they report every value that could not be read.
"""
import re
from typing import List, NamedTuple, Optional, Tuple

import pandas as pd

from app.services.dtypes import is_text

# A column gets a new type only if at least this share of its values can be read that way.
MIN_READABLE = 0.95
# Common ways to write "no value"; they do not count as unreadable.
PLACEHOLDERS = {"", "-", "--", "n/a", "na", "#n/a", "nan", "null", "none", "missing", "?", ".."}

_NUMBER = re.compile(r"(\()?([-+]?)([$€£¥₹]?)\s?([-+]?)((?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d*)?|\.\d+)(e[-+]?\d+)?\s?(%?)(\))?", re.I)
_TIME = r"(?:[ T](\d{1,2}:\d{2}(?::\d{2}(?:\.\d+)?)?))?"
_DAY_OR_MONTH_FIRST = re.compile(r"(\d{1,2})([/.\-])(\d{1,2})\2(\d{4})" + _TIME)
_YEAR_FIRST = re.compile(r"(\d{4})([/.\-])(\d{1,2})\2(\d{1,2})" + _TIME)
_NAMED_MONTH = ("%d %b %Y", "%d %B %Y", "%d-%b-%Y", "%d-%B-%Y", "%b %d, %Y", "%B %d, %Y", "%b %d %Y", "%B %d %Y")


class Repair(NamedTuple):
    values: pd.Series
    # Values that were neither readable nor a placeholder; they are missing in `values`.
    unreadable: int
    # Placeholders such as "N/A" that became missing.
    placeholders: int


def _texts(series: pd.Series) -> Optional[pd.Series]:
    """Number of times each distinct text occurs, or None if the column holds other values too."""
    present = series.dropna()
    if present.empty or not is_text(series):
        return None
    counts = present.value_counts()
    return counts if all(isinstance(v, str) for v in counts.index) else None


def _apply(series: pd.Series, counts: pd.Series, parsed: dict) -> Optional[Repair]:
    """Replace each distinct text by its parsed value, if enough of them could be read."""
    placeholders = unreadable = readable = 0
    for text, count in counts.items():
        if parsed.get(text) is not None:
            readable += int(count)
        elif text.strip().lower() in PLACEHOLDERS:
            placeholders += int(count)
        else:
            unreadable += int(count)
    if not readable or readable < MIN_READABLE * (readable + unreadable):
        return None
    return Repair(series.astype(object).map(parsed), unreadable, placeholders)


def text_to_number(series: pd.Series) -> Optional[Repair]:
    """Read text such as "1,250", "$96.50" or "(12)" as numbers. Codes such as "007" stay text."""
    counts = _texts(series)
    if counts is None:
        return None
    parsed, symbols, percents, plain = {}, set(), 0, 0
    for text in counts.index:
        match = _NUMBER.fullmatch(text.strip())
        if not match:
            continue
        opened, sign, symbol, inner_sign, digits, exponent, percent, closed = match.groups()
        if bool(opened) != bool(closed) or (sign and inner_sign) or (opened and (sign or inner_sign)):
            continue
        whole = digits.split(".")[0]
        # Leading zeros and very long digit strings are codes, not amounts.
        if re.match(r"0\d", whole) or len(whole.replace(",", "")) > 15:
            return None
        value = float(digits.replace(",", "") + (exponent or ""))
        parsed[text] = -value if opened or "-" in (sign, inner_sign) else value
        if symbol:
            symbols.add(symbol)
        percents, plain = percents + bool(percent), plain + (not percent)
    # Amounts in several currencies, or percentages next to plain numbers, cannot share one column.
    if len(symbols) > 1 or (percents and plain):
        return None
    repair = _apply(series, counts, parsed)
    if repair is None:
        return None
    values = pd.to_numeric(repair.values)
    whole_numbers = values.notna().all() and (values % 1 == 0).all() and values.abs().max() < 2**53
    return repair._replace(values=values.astype("int64") if whole_numbers else values.astype("float64"))


def day_comes_first(counts: pd.Series) -> Optional[bool]:
    """
    Decide between day/month and month/day from values above 12. None if nothing decides it:
    guessing would silently swap days and months.
    """
    first = second = 0
    for text, count in counts.items():
        match = _DAY_OR_MONTH_FIRST.fullmatch(text.strip())
        if match:
            first += int(count) if int(match[1]) > 12 else 0
            second += int(count) if int(match[3]) > 12 else 0
    if bool(first) == bool(second):
        return None
    return first > 0


def text_to_date(series: pd.Series) -> Optional[Repair]:
    """Read text such as "2021-12-15", "15/12/2021" or "15 Dec 2021" as dates."""
    counts = _texts(series)
    if counts is None:
        return None
    day_first = day_comes_first(counts)
    iso, named = {}, []
    for text in counts.index:
        value = text.strip()
        match = _YEAR_FIRST.fullmatch(value)
        if match:
            year, _, month, day, time = match.groups()
        else:
            match = _DAY_OR_MONTH_FIRST.fullmatch(value)
            if not match or day_first is None:
                if re.search(r"[A-Za-z]{3}", value) and re.search(r"\d{4}", value):
                    named.append(text)
                continue
            first, _, second, year, time = match.groups()
            day, month = (first, second) if day_first else (second, first)
        iso[text] = f"{year}-{int(month):02d}-{int(day):02d}T{(time or '00:00').zfill(5)}"
    parsed = {}
    if iso:
        moments = pd.to_datetime(pd.Series(iso), format="ISO8601", errors="coerce").dropna()
        parsed.update(moments.items())
    for pattern in _NAMED_MONTH if named else ():
        moments = pd.to_datetime(pd.Series(named, index=named), format=pattern, errors="coerce").dropna()
        parsed.update({text: moment for text, moment in moments.items() if text not in parsed})
    repair = _apply(series, counts, parsed) if parsed else None
    return repair._replace(values=pd.to_datetime(repair.values)) if repair else None


def ambiguous_dates(series: pd.Series) -> bool:
    """True for a column of dates such as 03/04/2021 in which no value shows which part is the day."""
    counts = _texts(series)
    if counts is None:
        return False
    matching = sum(int(c) for text, c in counts.items() if _DAY_OR_MONTH_FIRST.fullmatch(text.strip()))
    return matching >= MIN_READABLE * int(counts.sum()) and day_comes_first(counts) is None


def _name(value: object) -> str:
    return re.sub(r"[\W_]+", "_", str(value).strip().lower()).strip("_")


def junk_rows(df: pd.DataFrame) -> pd.Series:
    """
    Marks rows that are not data: a repeated header row, or a row with the same word in every
    column although some of these columns otherwise hold numbers or dates.
    """
    junk = pd.Series(False, index=df.index)
    if len(df.columns) < 2 or not all(is_text(df.iloc[:, i]) for i in range(len(df.columns))):
        return junk  # Such a row would have turned every column into text.
    first = df.iloc[:, 0].astype(object)
    header, same = pd.Series(True, index=df.index), first.notna()
    for i, name in enumerate(df.columns):
        column = df.iloc[:, i].astype(object)
        titles = [v for v in column.dropna().unique() if _name(v) == _name(name)]
        header &= column.isin(titles) & column.notna()
        same &= column == first
    junk |= header
    same &= ~first.map(lambda v: bool(_NUMBER.fullmatch(str(v).strip())) or str(v).strip() == "").astype(bool)
    if len(df.columns) >= 3 and same.any():
        rest = df[~(same | header)]
        if any(text_to_number(rest.iloc[:, i]) or text_to_date(rest.iloc[:, i]) for i in range(len(df.columns))):
            junk |= same
    return junk


def repair_types(df: pd.DataFrame) -> Tuple[pd.DataFrame, List[str]]:
    """The data without junk rows and with real number and date columns; also names those columns."""
    df = df[~junk_rows(df)].reset_index(drop=True)
    changed = []
    for i, name in enumerate(df.columns):
        repair = text_to_number(df.iloc[:, i]) or text_to_date(df.iloc[:, i])
        if repair:
            df.isetitem(i, repair.values)
            changed.append(str(name))
    return df, changed
