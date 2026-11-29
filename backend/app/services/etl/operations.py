"""
Phase 5: Transformation Operations Library.

Provides deterministic, auditable, and isolated transformation primitives:
1. Column operations (select, rename, drop, reorder, derived AST)
2. Missing value handling (drop rows, fill scalar/mean/median/mode)
3. Type casting (numeric, text, datetime, boolean with strict failure/coerce policies)
4. Deduplication (all columns or subset with metrics tracking)
5. String normalization (trim, case, replacements, empty to null)
6. Numeric transformations (round, clip, scale, bin, abs with div-by-zero defense)
7. Filtering and sorting (structured conditions and multi-column sorting)
8. Grouping and aggregation (count, sum, mean, median, min, max, nunique with cardinality limits)
9. Tenant-safe dataset joins (inner, left, right, outer with expansion ratio safeguards)
"""
import re
from typing import Any, Dict, List, Optional, Tuple, Union
import numpy as np
import pandas as pd

from app.services.etl.evaluator import evaluate_derived_expression


# ──────────────────────────────────────────────
# 1. COLUMN OPERATIONS
# ──────────────────────────────────────────────

def apply_select_columns(df: pd.DataFrame, columns: List[str]) -> pd.DataFrame:
    if not columns:
        raise ValueError("select_columns requires a non-empty list of columns.")
    missing = [c for c in columns if c not in df.columns]
    if missing:
        raise ValueError(f"Columns not found in dataset: {missing}")
    return df[columns].copy()


def apply_rename_columns(df: pd.DataFrame, mapping: Dict[str, str]) -> pd.DataFrame:
    if not mapping:
        return df.copy()
    missing = [old_col for old_col in mapping.keys() if old_col not in df.columns]
    if missing:
        raise ValueError(f"Columns to rename not found in dataset: {missing}")
    
    # Check for target duplicate names
    new_cols = [mapping.get(c, c) for c in df.columns]
    if len(new_cols) != len(set(new_cols)):
        raise ValueError("Column rename creates duplicate column names in dataset.")
    
    return df.rename(columns=mapping)


def apply_drop_columns(df: pd.DataFrame, columns: List[str]) -> pd.DataFrame:
    if not columns:
        return df.copy()
    missing = [c for c in columns if c not in df.columns]
    if missing:
        raise ValueError(f"Columns to drop not found in dataset: {missing}")
    if len(columns) >= len(df.columns):
        raise ValueError("Cannot drop all columns from dataset.")
    return df.drop(columns=columns)


def apply_reorder_columns(df: pd.DataFrame, columns: List[str]) -> pd.DataFrame:
    if not columns:
        return df.copy()
    if set(columns) != set(df.columns):
        raise ValueError("reorder_columns must specify all columns present in the dataset.")
    return df[columns].copy()


def apply_derived_column(df: pd.DataFrame, new_column: str, expression: str) -> pd.DataFrame:
    if not new_column or not new_column.strip():
        raise ValueError("new_column name cannot be empty.")
    if not expression or not expression.strip():
        raise ValueError("expression cannot be empty.")

    series = evaluate_derived_expression(df, expression)
    df_copy = df.copy()
    df_copy[new_column.strip()] = series
    return df_copy


# ──────────────────────────────────────────────
# 2. MISSING-VALUE HANDLING
# ──────────────────────────────────────────────

def apply_handle_missing(
    df: pd.DataFrame,
    strategy: str,
    columns: Optional[List[str]] = None,
    fill_value: Any = None,
    drop_criteria: str = "any",
) -> pd.DataFrame:
    """
    strategy:
      - 'drop_rows': drop rows containing nulls (criteria 'any' or 'all')
      - 'fill_value': fill with explicit scalar value
      - 'fill_mean': fill numeric columns with mean
      - 'fill_median': fill numeric columns with median
      - 'fill_mode': fill with most frequent value
      - 'fill_forward': forward fill
      - 'fill_backward': backward fill
    """
    target_cols = columns if columns else list(df.columns)
    missing_cols = [c for c in target_cols if c not in df.columns]
    if missing_cols:
        raise ValueError(f"Columns not found in dataset: {missing_cols}")

    df_copy = df.copy()

    if strategy == "drop_rows":
        how = "all" if drop_criteria.lower() == "all" else "any"
        return df_copy.dropna(subset=target_cols, how=how)

    elif strategy == "fill_value":
        if fill_value is None:
            raise ValueError("fill_value strategy requires an explicit fill_value parameter.")
        for col in target_cols:
            df_copy[col] = df_copy[col].fillna(fill_value)
        return df_copy

    elif strategy == "fill_mean":
        for col in target_cols:
            if pd.api.types.is_numeric_dtype(df_copy[col]):
                mean_val = df_copy[col].mean(skipna=True)
                if not pd.isna(mean_val):
                    df_copy[col] = df_copy[col].fillna(mean_val)
        return df_copy

    elif strategy == "fill_median":
        for col in target_cols:
            if pd.api.types.is_numeric_dtype(df_copy[col]):
                median_val = df_copy[col].median(skipna=True)
                if not pd.isna(median_val):
                    df_copy[col] = df_copy[col].fillna(median_val)
        return df_copy

    elif strategy == "fill_mode":
        for col in target_cols:
            mode_series = df_copy[col].mode(dropna=True)
            if len(mode_series) > 0:
                df_copy[col] = df_copy[col].fillna(mode_series.iloc[0])
        return df_copy

    elif strategy == "fill_forward":
        df_copy[target_cols] = df_copy[target_cols].ffill()
        return df_copy

    elif strategy == "fill_backward":
        df_copy[target_cols] = df_copy[target_cols].bfill()
        return df_copy

    else:
        raise ValueError(f"Unsupported missing value strategy: '{strategy}'.")


# ──────────────────────────────────────────────
# 3. DATA TYPE CONVERSION
# ──────────────────────────────────────────────

def apply_cast_types(
    df: pd.DataFrame,
    casts: Dict[str, str],
    on_error: str = "fail",  # "fail", "coerce", "ignore"
) -> pd.DataFrame:
    """
    casts: dict of column -> target_type
    target_type: 'integer', 'float', 'string', 'boolean', 'datetime'
    """
    df_copy = df.copy()
    missing = [c for c in casts.keys() if c not in df.columns]
    if missing:
        raise ValueError(f"Columns to cast not found in dataset: {missing}")

    for col, target_type in casts.items():
        t = target_type.lower().strip()
        series = df_copy[col]

        if t in ("integer", "int", "int64"):
            if on_error == "fail":
                try:
                    # Check if non-null values can be safely converted to int
                    non_null = series.dropna()
                    int_converted = pd.to_numeric(non_null, errors="raise")
                    # Check for fraction truncation
                    if not (int_converted % 1 == 0).all():
                        raise ValueError(f"Column '{col}' has float fractions that cannot be converted to integer without data loss.")
                    df_copy[col] = pd.to_numeric(series, errors="raise").astype("Int64")
                except Exception as e:
                    raise ValueError(f"Failed to cast column '{col}' to integer: {str(e)}")
            elif on_error == "coerce":
                df_copy[col] = pd.to_numeric(series, errors="coerce").astype("Int64")
            else:  # ignore
                try:
                    df_copy[col] = pd.to_numeric(series, errors="ignore").astype("Int64")
                except Exception:
                    pass

        elif t in ("float", "float64", "double"):
            if on_error == "fail":
                try:
                    df_copy[col] = pd.to_numeric(series, errors="raise").astype(float)
                except Exception as e:
                    raise ValueError(f"Failed to cast column '{col}' to float: {str(e)}")
            elif on_error == "coerce":
                df_copy[col] = pd.to_numeric(series, errors="coerce").astype(float)
            else:
                try:
                    df_copy[col] = pd.to_numeric(series, errors="ignore").astype(float)
                except Exception:
                    pass

        elif t in ("string", "text", "str"):
            # Preserve nulls as null/None
            df_copy[col] = series.apply(lambda x: str(x) if pd.notna(x) else None)

        elif t in ("boolean", "bool"):
            true_vals = {"true", "1", "yes", "t", "y"}
            false_vals = {"false", "0", "no", "f", "n"}

            def parse_bool(v):
                if pd.isna(v):
                    return None
                if isinstance(v, bool):
                    return v
                s = str(v).strip().lower()
                if s in true_vals:
                    return True
                if s in false_vals:
                    return False
                if on_error == "fail":
                    raise ValueError(f"Value '{v}' in column '{col}' cannot be converted to boolean.")
                elif on_error == "coerce":
                    return None
                return v

            try:
                df_copy[col] = series.apply(parse_bool).astype("boolean")
            except Exception as e:
                raise ValueError(f"Failed to cast column '{col}' to boolean: {str(e)}")

        elif t in ("datetime", "timestamp", "date"):
            if on_error == "fail":
                try:
                    df_copy[col] = pd.to_datetime(series, errors="raise")
                except Exception as e:
                    raise ValueError(f"Failed to cast column '{col}' to datetime: {str(e)}")
            elif on_error == "coerce":
                df_copy[col] = pd.to_datetime(series, errors="coerce")
            else:
                try:
                    df_copy[col] = pd.to_datetime(series, errors="ignore")
                except Exception:
                    pass
        else:
            raise ValueError(f"Unsupported target cast type: '{target_type}'.")

    return df_copy


# ──────────────────────────────────────────────
# 4. DUPLICATE HANDLING
# ──────────────────────────────────────────────

def apply_deduplicate(
    df: pd.DataFrame,
    subset: Optional[List[str]] = None,
    keep: Union[str, bool] = "first",
) -> Tuple[pd.DataFrame, int]:
    """
    Removes duplicate rows.
    Returns: (cleaned_df, removed_rows_count)
    """
    if subset:
        missing = [c for c in subset if c not in df.columns]
        if missing:
            raise ValueError(f"Columns for deduplication subset not found: {missing}")

    initial_len = len(df)
    keep_val = keep if keep in ("first", "last", False) else "first"
    cleaned_df = df.drop_duplicates(subset=subset, keep=keep_val).copy()
    removed_count = initial_len - len(cleaned_df)
    return cleaned_df, removed_count


# ──────────────────────────────────────────────
# 5. STRING NORMALIZATION
# ──────────────────────────────────────────────

def apply_normalize_strings(
    df: pd.DataFrame,
    columns: List[str],
    trim: bool = True,
    case: Optional[str] = None,  # "lower", "upper", "title"
    replace: Optional[Dict[str, str]] = None,
    empty_to_null: bool = True,
) -> pd.DataFrame:
    df_copy = df.copy()
    missing = [c for c in columns if c not in df.columns]
    if missing:
        raise ValueError(f"Columns not found in dataset: {missing}")

    for col in columns:
        series = df_copy[col].astype(object)

        def norm_val(v):
            if pd.isna(v):
                return None
            s = str(v)
            if trim:
                s = s.strip()
            if replace:
                for old_val, new_val in replace.items():
                    s = s.replace(old_val, new_val)
            if case == "lower":
                s = s.lower()
            elif case == "upper":
                s = s.upper()
            elif case == "title":
                s = s.title()
            if empty_to_null and s == "":
                return None
            return s

        df_copy[col] = series.apply(norm_val)

    return df_copy


# ──────────────────────────────────────────────
# 6. NUMERIC TRANSFORMATIONS
# ──────────────────────────────────────────────

def apply_transform_numeric(
    df: pd.DataFrame,
    column: str,
    operation: str,
    decimals: Optional[int] = 2,
    clip_min: Optional[float] = None,
    clip_max: Optional[float] = None,
    bins: Optional[Union[int, List[float]]] = None,
    bin_labels: Optional[List[str]] = None,
) -> pd.DataFrame:
    """
    operation: 'round', 'clip', 'scale_min_max', 'scale_standard', 'abs', 'bin'
    """
    if column not in df.columns:
        raise ValueError(f"Column '{column}' not found in dataset.")

    df_copy = df.copy()
    series = pd.to_numeric(df_copy[column], errors="coerce")

    if operation == "round":
        df_copy[column] = series.round(decimals=decimals if decimals is not None else 2)

    elif operation == "clip":
        if clip_min is None and clip_max is None:
            raise ValueError("clip operation requires at least clip_min or clip_max.")
        df_copy[column] = series.clip(lower=clip_min, upper=clip_max)

    elif operation == "abs":
        df_copy[column] = series.abs()

    elif operation == "scale_min_max":
        val_min = series.min(skipna=True)
        val_max = series.max(skipna=True)
        if pd.isna(val_min) or pd.isna(val_max) or val_min == val_max:
            df_copy[column] = 0.0
        else:
            df_copy[column] = (series - val_min) / (val_max - val_min)

    elif operation == "scale_standard":
        mean_val = series.mean(skipna=True)
        std_val = series.std(skipna=True)
        if pd.isna(mean_val) or pd.isna(std_val) or std_val == 0:
            df_copy[column] = 0.0
        else:
            df_copy[column] = (series - mean_val) / std_val

    elif operation == "bin":
        num_bins = bins if bins is not None else 5
        labels = bin_labels if bin_labels else None
        try:
            binned = pd.cut(series, bins=num_bins, labels=labels)
            df_copy[f"{column}_binned"] = binned.astype(str).replace("nan", None)
        except Exception as e:
            raise ValueError(f"Binning failed for column '{column}': {str(e)}")

    else:
        raise ValueError(f"Unsupported numeric transformation operation: '{operation}'.")

    return df_copy


# ──────────────────────────────────────────────
# 7. FILTERING AND SORTING
# ──────────────────────────────────────────────

def apply_filter_rows(
    df: pd.DataFrame,
    conditions: List[Dict[str, Any]],
    logic: str = "and",
) -> pd.DataFrame:
    """
    conditions: list of {column: str, operator: str, value: Any}
    operators: eq, neq, gt, gte, lt, lte, in, not_in, contains, not_contains,
               is_null, is_not_null, starts_with, ends_with
    logic: 'and' or 'or'
    """
    if not conditions:
        return df.copy()

    mask_list: List[pd.Series] = []

    for cond in conditions:
        col = cond.get("column")
        op = cond.get("operator", "").lower().strip()
        val = cond.get("value")

        if col not in df.columns:
            raise ValueError(f"Filter column '{col}' not found in dataset.")

        series = df[col]

        if op in ("eq", "=="):
            mask_list.append(series == val)
        elif op in ("neq", "!="):
            mask_list.append(series != val)
        elif op in ("gt", ">"):
            mask_list.append(pd.to_numeric(series, errors="coerce") > float(val))
        elif op in ("gte", ">="):
            mask_list.append(pd.to_numeric(series, errors="coerce") >= float(val))
        elif op in ("lt", "<"):
            mask_list.append(pd.to_numeric(series, errors="coerce") < float(val))
        elif op in ("lte", "<="):
            mask_list.append(pd.to_numeric(series, errors="coerce") <= float(val))
        elif op == "in":
            if not isinstance(val, (list, tuple, set)):
                val = [val]
            mask_list.append(series.isin(val))
        elif op == "not_in":
            if not isinstance(val, (list, tuple, set)):
                val = [val]
            mask_list.append(~series.isin(val))
        elif op == "is_null":
            mask_list.append(series.isna())
        elif op == "is_not_null":
            mask_list.append(series.notna())
        elif op == "contains":
            mask_list.append(series.astype(str).str.contains(str(val), na=False, regex=False))
        elif op == "not_contains":
            mask_list.append(~series.astype(str).str.contains(str(val), na=False, regex=False))
        elif op == "starts_with":
            mask_list.append(series.astype(str).str.startswith(str(val), na=False))
        elif op == "ends_with":
            mask_list.append(series.astype(str).str.endswith(str(val), na=False))
        else:
            raise ValueError(f"Unsupported filter operator: '{op}'.")

    if not mask_list:
        return df.copy()

    final_mask = mask_list[0]
    use_or = logic.lower().strip() == "or"
    for m in mask_list[1:]:
        final_mask = (final_mask | m) if use_or else (final_mask & m)

    return df[final_mask].copy()


def apply_sort_rows(
    df: pd.DataFrame,
    sorts: List[Dict[str, Any]],
) -> pd.DataFrame:
    """
    sorts: list of {column: str, ascending: bool}
    """
    if not sorts:
        return df.copy()

    by_cols: List[str] = []
    asc_flags: List[bool] = []

    for s in sorts:
        col = s.get("column")
        if col not in df.columns:
            raise ValueError(f"Sort column '{col}' not found in dataset.")
        by_cols.append(col)
        asc_flags.append(bool(s.get("ascending", True)))

    return df.sort_values(by=by_cols, ascending=asc_flags).copy()


# ──────────────────────────────────────────────
# 8. GROUPING AND AGGREGATION
# ──────────────────────────────────────────────

def apply_aggregate(
    df: pd.DataFrame,
    group_by: List[str],
    aggregations: List[Dict[str, Any]],
    max_cardinality: int = 100_000,
) -> pd.DataFrame:
    """
    group_by: list of columns
    aggregations: list of {column: str, agg: str, output_name: Optional[str]}
      agg: 'count', 'sum', 'mean', 'median', 'min', 'max', 'nunique'
    """
    if not group_by:
        raise ValueError("Aggregation requires at least one group_by column.")
    missing_group = [c for c in group_by if c not in df.columns]
    if missing_group:
        raise ValueError(f"Group-by columns not found in dataset: {missing_group}")
    if not aggregations:
        raise ValueError("Aggregation requires at least one aggregation specification.")

    # Guard against explosive cardinality
    # Estimate distinct groups
    estimated_groups = 1
    for c in group_by:
        nunique = df[c].nunique(dropna=False)
        estimated_groups = min(estimated_groups * max(1, nunique), max_cardinality + 1)
    if estimated_groups > max_cardinality:
        raise ValueError(
            f"Grouping cardinality exceeds safe operational limit of {max_cardinality:,} distinct groups."
        )

    grouped = df.groupby(group_by, dropna=False)

    agg_dict: Dict[str, Any] = {}
    rename_dict: Dict[Tuple[str, str], str] = {}

    for spec in aggregations:
        col = spec.get("column")
        fn = spec.get("agg", "").lower().strip()
        out_name = spec.get("output_name") or f"{col}_{fn}"

        if col not in df.columns:
            raise ValueError(f"Aggregation column '{col}' not found in dataset.")

        if fn not in ("count", "sum", "mean", "median", "min", "max", "nunique"):
            raise ValueError(f"Unsupported aggregation function: '{fn}'.")

        # Validate numeric compatibility for sum, mean, median
        if fn in ("sum", "mean", "median") and not pd.api.types.is_numeric_dtype(df[col]):
            # Try to verify if it can be coerced
            numeric_test = pd.to_numeric(df[col], errors="coerce")
            if numeric_test.notna().sum() == 0:
                raise ValueError(f"Cannot perform numeric aggregation '{fn}' on non-numeric column '{col}'.")

        if col not in agg_dict:
            agg_dict[col] = []
        agg_dict[col].append(fn)
        rename_dict[(col, fn)] = out_name

    res = grouped.agg(agg_dict)

    # Flatten MultiIndex columns
    if isinstance(res.columns, pd.MultiIndex):
        flat_cols = []
        for c in res.columns:
            flat_cols.append(rename_dict.get((c[0], c[1]), f"{c[0]}_{c[1]}"))
        res.columns = flat_cols
    else:
        res = res.rename(columns={c: rename_dict.get((c, agg_dict[c][0]), c) for c in res.columns})

    return res.reset_index()


# ──────────────────────────────────────────────
# 9. DATASET JOINS
# ──────────────────────────────────────────────

def apply_join_datasets(
    left_df: pd.DataFrame,
    right_df: pd.DataFrame,
    join_type: str = "inner",  # 'inner', 'left', 'right', 'outer'
    left_on: Optional[List[str]] = None,
    right_on: Optional[List[str]] = None,
    suffixes: Tuple[str, str] = ("_left", "_right"),
    max_expansion_ratio: float = 10.0,
) -> pd.DataFrame:
    """
    Safely joins two DataFrames with key validation and explosive row expansion protection.
    """
    if not left_on or not right_on:
        raise ValueError("Join requires both left_on and right_on key lists.")
    if len(left_on) != len(right_on):
        raise ValueError(f"Mismatched join keys: left has {len(left_on)} keys, right has {len(right_on)}.")

    missing_left = [k for k in left_on if k not in left_df.columns]
    if missing_left:
        raise ValueError(f"Join keys not found in left dataset: {missing_left}")

    missing_right = [k for k in right_on if k not in right_df.columns]
    if missing_right:
        raise ValueError(f"Join keys not found in right dataset: {missing_right}")

    j_type = join_type.lower().strip()
    if j_type not in ("inner", "left", "right", "outer"):
        raise ValueError(f"Unsupported join type: '{join_type}'.")

    # Predict join expansion
    initial_rows = max(len(left_df), len(right_df), 1)

    joined = pd.merge(
        left_df,
        right_df,
        how=j_type,
        left_on=left_on,
        right_on=right_on,
        suffixes=suffixes,
    )

    if len(joined) > initial_rows * max_expansion_ratio:
        raise ValueError(
            f"Join expansion ratio ({len(joined) / initial_rows:.1f}x) exceeds safe limit of {max_expansion_ratio}x. "
            f"Potential Cartesian product detected."
        )

    return joined
