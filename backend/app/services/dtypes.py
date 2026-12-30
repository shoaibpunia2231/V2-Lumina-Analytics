"""Column type helpers that work for both classic `object` and pandas 3 `str` columns."""
import re
import warnings

import pandas as pd


def is_text(series: pd.Series) -> bool:
    dtype = series.dtype
    if isinstance(dtype, pd.CategoricalDtype):
        return False
    return bool(pd.api.types.is_object_dtype(dtype) or pd.api.types.is_string_dtype(dtype))


_ID_WORDS = {"id", "ids", "uuid", "guid", "token", "hash", "key", "index", "pk"}


def is_identifier(series: pd.Series) -> bool:
    """
    True for columns that name a record instead of describing it: an identifier word in the
    column name ("customer_id", "orderId", but not "humidity") and nearly unique values.
    """
    name = str(series.name)
    words = {word.lower() for word in re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+", name)}
    named_like_id = bool(words & _ID_WORDS) or re.fullmatch(
        r"(user|customer|client|order|product|item|row|record|transaction|employee|account)id", name.lower()
    ) is not None
    if not named_like_id or series.nunique(dropna=True) <= len(series) * 0.8:
        return False
    # Measurements with decimals are not identifiers, whatever the column is called.
    if pd.api.types.is_float_dtype(series):
        return bool((series.dropna() % 1 == 0).all())
    return True


def is_datetime_like(series: pd.Series) -> bool:
    """True for datetime columns and for text columns whose first values all parse as dates."""
    if pd.api.types.is_datetime64_any_dtype(series):
        return True
    if not is_text(series):
        return False
    sample = series.dropna().astype(str).head(20)
    # Plain numbers and words such as "may" or "sat" parse as dates but are not dates.
    if sample.empty or pd.to_numeric(sample, errors="coerce").notna().any():
        return False
    if not sample.str.contains(r"\d").all():
        return False
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return bool(pd.to_datetime(sample, errors="coerce").notna().all())
