"""
Phase 4: Exploratory Data Analysis (EDA) Service

Provides data exploration capabilities:
1. Univariate distributions (histograms, boxplots, frequency counts)
2. Correlation analysis (Pearson and Spearman correlation matrices)
3. Bivariate relationships (scatter plots, grouped stats, cross-tabulations)
4. Time series trend analysis
5. High-level EDA summary orchestration

All operations:
- Use Silver Parquet artifacts from Phase 3 storage
- Guard against NaN/Inf, zero variance, and division-by-zero
- Bound chart data points to EDA_MAX_CHART_POINTS
- Produce frontend-ready ChartSpec structures
"""
import math
import time
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from app.core.config import settings
from app.core.logging import logger
from app.db.models.dataset import Dataset
from app.services.profiling_service import (
    _classify_column_type,
    _get_silver_parquet_path,
    _load_dataframe,
    _safe_float,
    _safe_int,
)
from app.services.storage import BaseStorageService


def _compute_histogram(
    series: pd.Series,
    bins: Optional[int] = None,
) -> Dict[str, Any]:
    """Computes histogram bins and boxplot summary for a numeric series."""
    # A mostly numeric text column can hold single entries that are not numbers.
    clean = pd.to_numeric(series, errors="coerce").dropna().astype(float)
    if len(clean) == 0:
        return {
            "bins": [],
            "summary": {
                "min": None, "max": None, "mean": None, "median": None, "std": None
            },
        }

    num_bins = bins or settings.EDA_HISTOGRAM_BINS
    num_bins = max(2, min(num_bins, 200))

    val_min = clean.min()
    val_max = clean.max()

    if val_min == val_max:
        # Constant column
        return {
            "bins": [{
                "bin_start": _safe_float(val_min),
                "bin_end": _safe_float(val_max),
                "bin_center": _safe_float(val_min),
                "count": len(clean),
            }],
            "summary": {
                "min": _safe_float(val_min),
                "max": _safe_float(val_max),
                "mean": _safe_float(clean.mean()),
                "median": _safe_float(clean.median()),
                "std": 0.0,
            },
        }

    counts, bin_edges = np.histogram(clean, bins=num_bins)
    bin_list = []
    for i in range(len(counts)):
        b_start = _safe_float(bin_edges[i])
        b_end = _safe_float(bin_edges[i + 1])
        b_center = _safe_float((bin_edges[i] + bin_edges[i + 1]) / 2)
        bin_list.append({
            "bin_start": b_start,
            "bin_end": b_end,
            "bin_center": b_center,
            "count": int(counts[i]),
        })

    return {
        "bins": bin_list,
        "summary": {
            "min": _safe_float(val_min),
            "max": _safe_float(val_max),
            "mean": _safe_float(clean.mean()),
            "median": _safe_float(clean.median()),
            "std": _safe_float(clean.std()),
        },
    }


def _compute_boxplot_stats(series: pd.Series) -> Dict[str, Any]:
    """Computes five-number summary and IQR outliers for boxplot rendering."""
    # A mostly numeric text column can hold single entries that are not numbers.
    clean = pd.to_numeric(series, errors="coerce").dropna().astype(float)
    if len(clean) == 0:
        return {
            "min": None, "q1": None, "median": None, "q3": None, "max": None,
            "iqr": None, "outlier_count": 0, "outliers": [],
        }

    q1 = clean.quantile(0.25)
    med = clean.median()
    q3 = clean.quantile(0.75)
    iqr = q3 - q1

    lower_bound = q1 - 1.5 * iqr
    upper_bound = q3 + 1.5 * iqr

    # Whiskers (min and max data points within 1.5 IQR)
    non_outliers = clean[(clean >= lower_bound) & (clean <= upper_bound)]
    whisker_low = non_outliers.min() if len(non_outliers) > 0 else clean.min()
    whisker_high = non_outliers.max() if len(non_outliers) > 0 else clean.max()

    outliers = clean[(clean < lower_bound) | (clean > upper_bound)]
    outlier_samples = outliers.head(100).tolist()

    return {
        "min": _safe_float(whisker_low),
        "q1": _safe_float(q1),
        "median": _safe_float(med),
        "q3": _safe_float(q3),
        "max": _safe_float(whisker_high),
        "iqr": _safe_float(iqr),
        "outlier_count": len(outliers),
        "outliers": [_safe_float(o) for o in outlier_samples],
    }


def compute_distribution(
    dataset: Dataset,
    column: str,
    bins: Optional[int] = None,
    top_n: Optional[int] = None,
    storage: Optional[BaseStorageService] = None,
) -> Dict[str, Any]:
    """
    Computes distribution analysis charts for a single column.
    Produces histogram & boxplot for numeric, or frequency bar chart for categorical.
    """
    start_time = time.time()
    parquet_path = _get_silver_parquet_path(dataset, storage)
    if parquet_path is None:
        raise ValueError(f"No Silver Parquet artifact found for dataset {dataset.id}.")

    df, is_sampled, sample_size = _load_dataframe(parquet_path, columns=[column])
    if column not in df.columns:
        raise ValueError(f"Column '{column}' does not exist in dataset.")

    series = df[column]
    col_type = _classify_column_type(series)
    charts: List[Dict[str, Any]] = []
    warnings_list: List[str] = []

    if is_sampled:
        warnings_list.append(
            f"Distribution computed from a sample of {sample_size} rows."
        )

    if col_type == "numeric":
        not_numbers = int(series.notna().sum() - pd.to_numeric(series, errors="coerce").notna().sum())
        if not_numbers:
            warnings_list.append(f"{not_numbers:,} entries of {column} are not numbers and were left out.")
        # 1. Histogram Chart
        hist_data = _compute_histogram(series, bins=bins)
        charts.append({
            "chart_type": "histogram",
            "title": f"Distribution of {column}",
            "x_label": column,
            "y_label": "Frequency",
            "columns": [column],
            "data": hist_data,
            "is_sampled": is_sampled,
            "sample_size": sample_size,
        })

        # 2. Box Plot Chart
        box_data = _compute_boxplot_stats(series)
        charts.append({
            "chart_type": "boxplot",
            "title": f"Box Plot of {column}",
            "x_label": column,
            "columns": [column],
            "data": box_data,
            "is_sampled": is_sampled,
            "sample_size": sample_size,
        })

    elif col_type in ("categorical", "mixed", "unknown"):
        # Frequency Bar Chart
        max_cats = top_n or settings.PROFILING_MAX_CATEGORIES
        val_counts = series.value_counts(dropna=False)
        total_count = len(series)

        top_cats = val_counts.head(max_cats)
        other_count = int(val_counts.iloc[max_cats:].sum()) if len(val_counts) > max_cats else 0

        categories = []
        for val, cnt in top_cats.items():
            label = "null" if pd.isna(val) else str(val)
            pct = _safe_float(cnt / total_count * 100) if total_count > 0 else 0.0
            categories.append({
                "value": label,
                "count": int(cnt),
                "percentage": pct,
            })

        charts.append({
            "chart_type": "bar",
            "title": f"Category Distribution of {column}",
            "x_label": column,
            "y_label": "Count",
            "columns": [column],
            "data": {
                "categories": categories,
                "other_count": other_count,
                "total_distinct": int(series.nunique(dropna=True)),
            },
            "is_sampled": is_sampled,
            "sample_size": sample_size,
        })

    elif col_type == "datetime":
        dt_series = pd.to_datetime(series, errors="coerce").dropna()
        if len(dt_series) > 0:
            # Aggregate by sensible frequency (daily or monthly)
            span_days = (dt_series.max() - dt_series.min()).days
            freq = "D" if span_days <= 90 else ("M" if span_days <= 1825 else "Y")
            counts_dt = dt_series.dt.to_period(freq).value_counts().sort_index()

            points = [
                {"timestamp": str(p), "count": int(c)}
                for p, c in counts_dt.items()
            ]

            charts.append({
                "chart_type": "line",
                "title": f"Temporal Distribution of {column}",
                "x_label": column,
                "y_label": "Records",
                "columns": [column],
                "data": {"points": points, "frequency": freq},
                "is_sampled": is_sampled,
                "sample_size": sample_size,
            })

    elif col_type == "boolean":
        val_counts = series.value_counts(dropna=False)
        categories = [
            {"value": "True", "count": int(val_counts.get(True, 0))},
            {"value": "False", "count": int(val_counts.get(False, 0))},
        ]
        if series.isnull().sum() > 0:
            categories.append({"value": "null", "count": int(series.isnull().sum())})

        charts.append({
            "chart_type": "bar",
            "title": f"Boolean Distribution of {column}",
            "x_label": column,
            "y_label": "Count",
            "columns": [column],
            "data": {"categories": categories},
            "is_sampled": is_sampled,
            "sample_size": sample_size,
        })

    duration = round(time.time() - start_time, 3)

    return {
        "dataset_id": str(dataset.id),
        "dataset_version": dataset.active_version,
        "analysis_type": "distribution",
        "status": "completed",
        "charts": charts,
        "summary": {
            "column": column,
            "type": col_type,
            "total_rows": len(series),
            "null_count": int(series.isnull().sum()),
        },
        "is_sampled": is_sampled,
        "sample_size": sample_size,
        "duration_seconds": duration,
        "warnings": warnings_list,
    }


def compute_correlation(
    dataset: Dataset,
    columns: Optional[List[str]] = None,
    method: str = "pearson",
    storage: Optional[BaseStorageService] = None,
) -> Dict[str, Any]:
    """
    Computes correlation matrix (Pearson or Spearman) across numeric columns.
    Limits columns to EDA_MAX_CORRELATION_COLUMNS to prevent O(N^2) memory exhaustion.
    """
    start_time = time.time()
    method_lower = method.lower()
    if method_lower not in ("pearson", "spearman"):
        raise ValueError(f"Unsupported correlation method: '{method}'. Valid options: 'pearson', 'spearman'.")

    parquet_path = _get_silver_parquet_path(dataset, storage)
    if parquet_path is None:
        raise ValueError(f"No Silver Parquet artifact found for dataset {dataset.id}.")

    # Load data
    df, is_sampled, sample_size = _load_dataframe(parquet_path, columns=columns)
    warnings_list: List[str] = []

    if is_sampled:
        warnings_list.append(f"Correlation computed from a sample of {sample_size} rows.")

    # Filter to numeric columns only
    numeric_cols: List[str] = []
    for col in df.columns:
        if _classify_column_type(df[col]) == "numeric":
            # Check non-null count and variance
            clean = pd.to_numeric(df[col], errors="coerce").dropna()
            if len(clean) > 1 and clean.std() > 0:
                numeric_cols.append(col)
            elif clean.std() == 0:
                warnings_list.append(f"Column '{col}' has zero variance and was excluded from correlation.")

    # Bounded columns limit
    max_cols = settings.EDA_MAX_CORRELATION_COLUMNS
    if len(numeric_cols) > max_cols:
        warnings_list.append(
            f"Dataset has {len(numeric_cols)} numeric columns. Analysis limited to the first {max_cols} columns."
        )
        numeric_cols = numeric_cols[:max_cols]

    if len(numeric_cols) < 2:
        return {
            "dataset_id": str(dataset.id),
            "dataset_version": dataset.active_version,
            "analysis_type": "correlation",
            "status": "completed",
            "charts": [],
            "summary": {
                "method": method_lower,
                "column_count": len(numeric_cols),
                "numeric_columns": numeric_cols,
            },
            "is_sampled": is_sampled,
            "sample_size": sample_size,
            "duration_seconds": round(time.time() - start_time, 3),
            "warnings": warnings_list + ["At least two numeric columns with non-zero variance are required for correlation."],
        }

    # Compute correlation matrix using pandas
    numeric_df = df[numeric_cols].apply(pd.to_numeric, errors="coerce")
    corr_matrix = numeric_df.corr(method=method_lower)

    # Format 2D matrix safely (no NaN/Inf)
    matrix_data: List[List[Optional[float]]] = []
    pairs: List[Dict[str, Any]] = []

    for i, col_1 in enumerate(numeric_cols):
        row: List[Optional[float]] = []
        for j, col_2 in enumerate(numeric_cols):
            val = _safe_float(corr_matrix.loc[col_1, col_2])
            row.append(val)
            # Add to top pairs list (upper triangle only, excluding diagonal)
            if j > i and val is not None:
                pairs.append({
                    "column_1": col_1,
                    "column_2": col_2,
                    "correlation": val,
                    "abs_correlation": round(abs(val), 6),
                })
        matrix_data.append(row)

    # Sort pairs by absolute correlation descending
    pairs.sort(key=lambda p: p["abs_correlation"], reverse=True)

    chart = {
        "chart_type": "heatmap",
        "title": f"Correlation Matrix ({method_lower.title()})",
        "columns": numeric_cols,
        "data": {
            "columns": numeric_cols,
            "matrix": matrix_data,
            "top_correlated_pairs": pairs[:20],
        },
        "metadata": {
            "method": method_lower,
            "column_count": len(numeric_cols),
        },
        "is_sampled": is_sampled,
        "sample_size": sample_size,
    }

    duration = round(time.time() - start_time, 3)

    return {
        "dataset_id": str(dataset.id),
        "dataset_version": dataset.active_version,
        "analysis_type": "correlation",
        "status": "completed",
        "charts": [chart],
        "summary": {
            "method": method_lower,
            "column_count": len(numeric_cols),
            "columns": numeric_cols,
            "strongest_positive": next((p for p in pairs if p["correlation"] > 0), None),
            "strongest_negative": next((p for p in pairs if p["correlation"] < 0), None),
        },
        "is_sampled": is_sampled,
        "sample_size": sample_size,
        "duration_seconds": duration,
        "warnings": warnings_list,
    }


def compute_relationship(
    dataset: Dataset,
    column_x: str,
    column_y: str,
    sample_size: Optional[int] = None,
    storage: Optional[BaseStorageService] = None,
) -> Dict[str, Any]:
    """
    Computes bivariate relationship between two columns.
    Handles numeric-numeric (scatter + correlation + trend line),
    numeric-categorical (grouped stats/boxplots), and categorical-categorical (cross-tabulation).
    """
    start_time = time.time()
    parquet_path = _get_silver_parquet_path(dataset, storage)
    if parquet_path is None:
        raise ValueError(f"No Silver Parquet artifact found for dataset {dataset.id}.")

    df, is_sampled, initial_sample_size = _load_dataframe(
        parquet_path, columns=[column_x, column_y]
    )

    if column_x not in df.columns:
        raise ValueError(f"Column '{column_x}' does not exist in dataset.")
    if column_y not in df.columns:
        raise ValueError(f"Column '{column_y}' does not exist in dataset.")

    type_x = _classify_column_type(df[column_x])
    type_y = _classify_column_type(df[column_y])

    charts: List[Dict[str, Any]] = []
    warnings_list: List[str] = []
    summary: Dict[str, Any] = {
        "column_x": column_x,
        "type_x": type_x,
        "column_y": column_y,
        "type_y": type_y,
    }

    if is_sampled:
        warnings_list.append(
            f"Relationship computed from an initial sample of {initial_sample_size} rows."
        )

    # 1. Numeric vs Numeric -> Scatter Plot
    if type_x == "numeric" and type_y == "numeric":
        sub_df = pd.DataFrame({
            "x": pd.to_numeric(df[column_x], errors="coerce"),
            "y": pd.to_numeric(df[column_y], errors="coerce"),
        }).dropna()

        # Scatter points capping
        max_points = sample_size or settings.EDA_MAX_CHART_POINTS
        points_sampled = False
        actual_points = len(sub_df)

        if len(sub_df) > max_points:
            sub_df = sub_df.sample(n=max_points, random_state=42)
            points_sampled = True
            warnings_list.append(
                f"Scatter plot sample limited to {max_points} points from {actual_points} total valid rows."
            )

        points = [
            {"x": _safe_float(r.x), "y": _safe_float(r.y)}
            for r in sub_df.itertuples(index=False)
        ]

        # Calculate Pearson, Spearman, and linear regression
        pearson_val = _safe_float(sub_df["x"].corr(sub_df["y"], method="pearson"))
        try:
            spearman_val = _safe_float(sub_df["x"].corr(sub_df["y"], method="spearman"))
        except Exception:
            spearman_val = None

        regression_spec = None
        if len(sub_df) > 2 and sub_df["x"].std() > 0:
            try:
                slope, intercept = np.polyfit(sub_df["x"].values, sub_df["y"].values, 1)
                r_val = np.corrcoef(sub_df["x"].values, sub_df["y"].values)[0, 1]
                r_squared = _safe_float(r_val ** 2) if not np.isnan(r_val) else None
                regression_spec = {
                    "slope": _safe_float(slope),
                    "intercept": _safe_float(intercept),
                    "r_squared": r_squared,
                }
            except Exception:
                regression_spec = None

        charts.append({
            "chart_type": "scatter",
            "title": f"{column_y} vs {column_x}",
            "x_label": column_x,
            "y_label": column_y,
            "columns": [column_x, column_y],
            "data": {
                "points": points,
                "regression": regression_spec,
            },
            "metadata": {
                "pearson_correlation": pearson_val,
                "spearman_correlation": spearman_val,
                "total_valid_pairs": actual_points,
            },
            "is_sampled": is_sampled or points_sampled,
            "sample_size": len(points),
        })

        summary.update({
            "relationship_type": "numeric_vs_numeric",
            "pearson": pearson_val,
            "spearman": spearman_val,
            "regression": regression_spec,
        })

    # 2. Categorical vs Numeric (or vice-versa) -> Grouped Boxplot / Bar
    elif (type_x in ("categorical", "boolean") and type_y == "numeric") or (
        type_y in ("categorical", "boolean") and type_x == "numeric"
    ):
        cat_col = column_x if type_x in ("categorical", "boolean") else column_y
        num_col = column_y if type_x in ("categorical", "boolean") else column_x

        sub_df = pd.DataFrame({
            "cat": df[cat_col].fillna("null").astype(str),
            "num": pd.to_numeric(df[num_col], errors="coerce"),
        }).dropna(subset=["num"])

        # Limit to top N categories
        top_cats = sub_df["cat"].value_counts().head(20).index.tolist()
        sub_df = sub_df[sub_df["cat"].isin(top_cats)]

        groups = []
        for cat_val, grp in sub_df.groupby("cat"):
            clean_num = grp["num"]
            if len(clean_num) > 0:
                groups.append({
                    "category": str(cat_val),
                    "count": len(clean_num),
                    "mean": _safe_float(clean_num.mean()),
                    "median": _safe_float(clean_num.median()),
                    "min": _safe_float(clean_num.min()),
                    "max": _safe_float(clean_num.max()),
                    "q1": _safe_float(clean_num.quantile(0.25)),
                    "q3": _safe_float(clean_num.quantile(0.75)),
                    "std": _safe_float(clean_num.std()),
                })

        # Sort groups by count descending
        groups.sort(key=lambda g: g["count"], reverse=True)

        charts.append({
            "chart_type": "boxplot",
            "title": f"{num_col} grouped by {cat_col}",
            "x_label": cat_col,
            "y_label": num_col,
            "columns": [cat_col, num_col],
            "data": {"groups": groups},
            "is_sampled": is_sampled,
            "sample_size": len(sub_df),
        })

        summary.update({
            "relationship_type": "categorical_vs_numeric",
            "category_column": cat_col,
            "numeric_column": num_col,
            "group_count": len(groups),
        })

    # 3. Categorical vs Categorical -> Contingency Table / Crosstab
    elif type_x in ("categorical", "boolean") and type_y in ("categorical", "boolean"):
        sub_df = pd.DataFrame({
            "x": df[column_x].fillna("null").astype(str),
            "y": df[column_y].fillna("null").astype(str),
        })

        # Limit categories to avoid explosion
        top_x = sub_df["x"].value_counts().head(15).index.tolist()
        top_y = sub_df["y"].value_counts().head(15).index.tolist()

        filtered_df = sub_df[sub_df["x"].isin(top_x) & sub_df["y"].isin(top_y)]
        ct = pd.crosstab(filtered_df["x"], filtered_df["y"])

        crosstab_matrix = []
        for row_label in ct.index:
            row_data = [int(ct.loc[row_label, col_label]) for col_label in ct.columns]
            crosstab_matrix.append(row_data)

        charts.append({
            "chart_type": "crosstab",
            "title": f"Cross-tabulation: {column_x} vs {column_y}",
            "x_label": column_x,
            "y_label": column_y,
            "columns": [column_x, column_y],
            "data": {
                "x_categories": [str(x) for x in ct.index],
                "y_categories": [str(y) for y in ct.columns],
                "matrix": crosstab_matrix,
            },
            "is_sampled": is_sampled,
            "sample_size": len(filtered_df),
        })

        summary.update({
            "relationship_type": "categorical_vs_categorical",
            "x_categories_count": len(ct.index),
            "y_categories_count": len(ct.columns),
        })

    # 4. Datetime vs Numeric -> Time-series Line Chart
    elif (type_x == "datetime" and type_y == "numeric") or (type_y == "datetime" and type_x == "numeric"):
        date_col = column_x if type_x == "datetime" else column_y
        num_col = column_y if type_x == "datetime" else column_x

        sub_df = pd.DataFrame({
            "dt": pd.to_datetime(df[date_col], errors="coerce"),
            "num": pd.to_numeric(df[num_col], errors="coerce"),
        }).dropna()

        if len(sub_df) > 0:
            span_days = (sub_df["dt"].max() - sub_df["dt"].min()).days
            freq = "D" if span_days <= 90 else ("M" if span_days <= 1825 else "Y")

            agg = sub_df.groupby(sub_df["dt"].dt.to_period(freq))["num"].agg(["mean", "count"]).reset_index()
            points = [
                {
                    "timestamp": str(r.dt),
                    "mean_value": _safe_float(r["mean"]),
                    "count": int(r["count"]),
                }
                for _, r in agg.iterrows()
            ]

            charts.append({
                "chart_type": "line",
                "title": f"{num_col} Trend over {date_col}",
                "x_label": date_col,
                "y_label": num_col,
                "columns": [date_col, num_col],
                "data": {"points": points, "frequency": freq},
                "is_sampled": is_sampled,
                "sample_size": len(sub_df),
            })

            summary.update({
                "relationship_type": "timeseries",
                "date_column": date_col,
                "numeric_column": num_col,
            })

    duration = round(time.time() - start_time, 3)

    return {
        "dataset_id": str(dataset.id),
        "dataset_version": dataset.active_version,
        "analysis_type": "relationship",
        "status": "completed",
        "charts": charts,
        "summary": summary,
        "is_sampled": is_sampled,
        "sample_size": len(df),
        "duration_seconds": duration,
        "warnings": warnings_list,
    }


def run_eda(
    dataset: Dataset,
    analysis_type: str,
    columns: Optional[List[str]] = None,
    config: Optional[Dict[str, Any]] = None,
    storage: Optional[BaseStorageService] = None,
) -> Dict[str, Any]:
    """
    High-level EDA runner.
    Supported analysis_types:
    - 'summary': runs an overview suite (top distributions + correlation heatmap)
    - 'univariate': distributions for requested column(s)
    - 'bivariate': relationship between requested column pair
    - 'correlation': correlation matrix
    """
    config = config or {}
    start_time = time.time()

    if analysis_type == "correlation":
        method = config.get("method", "pearson")
        return compute_correlation(dataset, columns=columns, method=method, storage=storage)

    elif analysis_type == "univariate":
        if not columns or len(columns) == 0:
            raise ValueError("At least one column is required for univariate analysis.")
        col = columns[0]
        bins = config.get("bins")
        top_n = config.get("top_n")
        return compute_distribution(dataset, column=col, bins=bins, top_n=top_n, storage=storage)

    elif analysis_type == "bivariate":
        if not columns or len(columns) < 2:
            raise ValueError("Exactly two columns (x and y) are required for bivariate analysis.")
        sample_sz = config.get("sample_size")
        return compute_relationship(
            dataset, column_x=columns[0], column_y=columns[1], sample_size=sample_sz, storage=storage
        )

    elif analysis_type == "summary":
        # Multi-chart overview:
        # 1. Profile key numeric and categorical columns
        # 2. Add correlation heatmap if multiple numeric columns
        parquet_path = _get_silver_parquet_path(dataset, storage)
        if parquet_path is None:
            raise ValueError(f"No Silver Parquet artifact found for dataset {dataset.id}.")

        df, is_sampled, sample_size = _load_dataframe(parquet_path)
        all_charts: List[Dict[str, Any]] = []
        warnings_list: List[str] = []

        if is_sampled:
            warnings_list.append(f"EDA summary computed from a sample of {sample_size} rows.")

        # Classify all columns
        type_map = {col: _classify_column_type(df[col]) for col in df.columns}
        numeric_cols = [c for c, t in type_map.items() if t == "numeric"]
        cat_cols = [c for c, t in type_map.items() if t in ("categorical", "boolean")]

        # Top 3 numeric distributions
        for num_col in numeric_cols[:3]:
            try:
                dist = compute_distribution(dataset, column=num_col, storage=storage)
                all_charts.extend(dist.get("charts", []))
                warnings_list.extend(w for w in dist.get("warnings", []) if "are not numbers" in w)
            except Exception as e:
                warnings_list.append(f"Could not compute distribution for {num_col}: {str(e)}")

        # Top 3 categorical distributions
        for cat_col in cat_cols[:3]:
            try:
                dist = compute_distribution(dataset, column=cat_col, storage=storage)
                all_charts.extend(dist.get("charts", []))
            except Exception as e:
                warnings_list.append(f"Could not compute distribution for {cat_col}: {str(e)}")

        # Correlation if >= 2 numeric
        if len(numeric_cols) >= 2:
            try:
                corr = compute_correlation(dataset, columns=numeric_cols[:15], storage=storage)
                all_charts.extend(corr.get("charts", []))
            except Exception as e:
                warnings_list.append(f"Could not compute correlation: {str(e)}")

        duration = round(time.time() - start_time, 3)

        return {
            "dataset_id": str(dataset.id),
            "dataset_version": dataset.active_version,
            "analysis_type": "summary",
            "status": "completed",
            "charts": all_charts,
            "summary": {
                "total_charts": len(all_charts),
                "numeric_columns_count": len(numeric_cols),
                "categorical_columns_count": len(cat_cols),
            },
            "is_sampled": is_sampled,
            "sample_size": sample_size,
            "duration_seconds": duration,
            "warnings": warnings_list,
        }

    else:
        raise ValueError(
            f"Unsupported EDA analysis_type: '{analysis_type}'. "
            f"Valid options: 'summary', 'univariate', 'bivariate', 'correlation'."
        )
