"""
Data quality scores with documented formulas (all in percent, 0-100).

completeness = non-missing cells / all cells. Blank strings count as missing.
uniqueness   = rows that are not an exact repeat of an earlier row / all rows.
validity     = usable values / non-missing values. A value is unusable when it is an
               infinite number, or text in a column whose values are mostly (>50%) numbers.
consistency  = text values written the way most equal values are written / all text values,
               where values are equal if they match after trimming and ignoring case.
               Only columns with at most PROFILING_MAX_CATEGORIES distinct values count.
overall      = plain average of the four scores.

Outliers (outside Q1 - 1.5*IQR .. Q3 + 1.5*IQR) are reported but do not lower the score:
an extreme value is not necessarily an error.
"""
from typing import Any, Dict, List

import numpy as np
import pandas as pd

from app.core.config import settings
from app.services.dtypes import is_text

FORMULAS = {
    "completeness": "non-missing cells / all cells x 100 (blank text counts as missing)",
    "uniqueness": "rows that are not exact repeats / all rows x 100",
    "validity": "usable values / non-missing values x 100 (unusable: infinite numbers, text in mostly numeric columns)",
    "consistency": "text values in their most common spelling / text values x 100 (compared ignoring case and outer spaces)",
    "overall": "average of completeness, uniqueness, validity and consistency",
    "outliers": "values outside Q1 - 1.5 x IQR to Q3 + 1.5 x IQR; reported separately, not part of the score",
}


def _pct(part: float, whole: float) -> float:
    """Percentage rounded down, so 100.0 always means 'no exceptions at all'."""
    if whole <= 0:
        return 100.0
    return float(np.floor(part / whole * 10000) / 100)


def count_outliers(values: pd.Series) -> Dict[str, Any]:
    clean = pd.to_numeric(values, errors="coerce").replace([np.inf, -np.inf], np.nan).dropna()
    if len(clean) < 4:
        return {"count": 0, "checked": int(len(clean)), "lower": None, "upper": None}
    q1, q3 = float(clean.quantile(0.25)), float(clean.quantile(0.75))
    iqr = q3 - q1
    if iqr <= 0:
        return {"count": 0, "checked": int(len(clean)), "lower": None, "upper": None}
    lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    return {
        "count": int(((clean < lower) | (clean > upper)).sum()),
        "checked": int(len(clean)),
        "lower": lower,
        "upper": upper,
    }


def score_quality(df: pd.DataFrame) -> Dict[str, Any]:
    """Compute the scores and the counts behind them for a non-empty DataFrame."""
    if len(df) == 0 or len(df.columns) == 0:
        raise ValueError("Quality scores need at least one row and one column.")

    rows, cells = len(df), len(df) * len(df.columns)
    missing = invalid = present = inconsistent = text_values = outliers = outliers_checked = 0
    columns: List[Dict[str, Any]] = []

    for name in df.columns:
        series = df[name]
        column_missing = int(series.isna().sum())
        column_invalid = column_inconsistent = 0
        column_outliers: Dict[str, Any] = {"count": 0, "checked": 0}

        if is_text(series):
            text = series.dropna().astype(str)
            blank = text.str.strip() == ""
            column_missing += int(blank.sum())
            text = text[~blank]
            numeric_count = int(pd.to_numeric(text, errors="coerce").notna().sum())
            if len(text) and 0.5 < numeric_count / len(text) < 1:
                column_invalid = len(text) - numeric_count
            if 1 < text.nunique() <= settings.PROFILING_MAX_CATEGORIES:
                keys = text.str.strip().str.casefold()
                per_spelling = text.groupby([keys, text]).size()
                column_inconsistent = int(len(text) - per_spelling.groupby(level=0).max().sum())
                text_values += len(text)
        elif pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(series):
            column_invalid = int(np.isinf(series.to_numpy(dtype=float, na_value=np.nan)).sum())
            column_outliers = count_outliers(series)

        missing += column_missing
        invalid += column_invalid
        present += rows - column_missing
        inconsistent += column_inconsistent
        outliers += column_outliers["count"]
        outliers_checked += column_outliers["checked"]
        columns.append(
            {
                "column": str(name),
                "missing_count": column_missing,
                "missing_pct": round(column_missing / rows * 100, 2),
                "invalid_count": column_invalid,
                "inconsistent_count": column_inconsistent,
                "outlier_count": column_outliers["count"],
            }
        )

    duplicates = int(df.duplicated().sum())
    scores = {
        "completeness": _pct(cells - missing, cells),
        "uniqueness": _pct(rows - duplicates, rows),
        "validity": _pct(present - invalid, present),
        "consistency": _pct(text_values - inconsistent, text_values),
    }
    scores["overall"] = round(sum(scores.values()) / 4, 2)
    return {
        "scores": scores,
        "row_count": rows,
        "column_count": len(df.columns),
        "missing_cells": missing,
        "missing_pct": round(missing / cells * 100, 2),
        "duplicate_rows": duplicates,
        "duplicate_pct": round(duplicates / rows * 100, 2),
        "invalid_values": invalid,
        "inconsistent_values": inconsistent,
        "outlier_values": outliers,
        "outlier_pct": round(outliers / outliers_checked * 100, 2) if outliers_checked else 0.0,
        "columns": columns,
        "formulas": FORMULAS,
    }
