"""
Phase 4: Data Quality Assessment Service

Produces actionable, evidence-based quality check results without
modifying or deleting the underlying data. Each check produces a
structured result with check_id, status, severity, and recommendation.

Quality checks are grouped into 5 categories:
1. Completeness — missing values, empty strings, all-null columns
2. Uniqueness — duplicate rows, duplicate column names, unique identifiers
3. Validity — invalid conversions, type mismatches
4. Consistency — mixed types, inconsistent formatting
5. Outliers — IQR-based outlier detection, constant columns, imbalanced categories
"""
import time
import math
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from app.core.config import settings
from app.core.logging import logger
from app.db.models.dataset import Dataset
from app.services.profiling_service import (
    _get_silver_parquet_path,
    _load_dataframe,
    _classify_column_type,
    _safe_float,
    _safe_int,
)
from app.services.dtypes import is_text
from app.services.quality_scoring import score_quality
from app.services.storage import BaseStorageService


def _make_check(
    check_id: str,
    check_name: str,
    category: str,
    status: str,
    severity: str,
    description: str,
    column: Optional[str] = None,
    metric_value: Any = None,
    metric_denominator: Optional[int] = None,
    recommendation: Optional[str] = None,
    is_exact: bool = True,
) -> Dict[str, Any]:
    """Builds a structured quality check result."""
    return {
        "check_id": check_id,
        "check_name": check_name,
        "category": category,
        "column": column,
        "status": status,
        "severity": severity,
        "description": description,
        "metric_value": metric_value,
        "metric_denominator": metric_denominator,
        "recommendation": recommendation,
        "is_exact": is_exact,
    }


# ──────────────────────────────────────────────
# COMPLETENESS CHECKS
# ──────────────────────────────────────────────

def _check_completeness(df: pd.DataFrame) -> List[Dict[str, Any]]:
    """Evaluates missing values across the dataset."""
    checks: List[Dict[str, Any]] = []
    total_rows = len(df)

    # Check 1: Overall missing percentage
    total_cells = total_rows * len(df.columns)
    total_missing = int(df.isnull().sum().sum())
    missing_pct = _safe_float(total_missing / total_cells * 100) if total_cells > 0 else 0.0

    if missing_pct == 0.0:
        status, severity = "pass", "info"
        desc = "No missing values detected in the dataset."
    elif missing_pct < 5.0:
        status, severity = "pass", "info"
        desc = f"Overall missing value percentage is {missing_pct}% ({total_missing} of {total_cells} cells)."
    elif missing_pct < 20.0:
        status, severity = "warning", "medium"
        desc = f"Moderate missing value percentage: {missing_pct}% ({total_missing} of {total_cells} cells)."
    else:
        status, severity = "fail", "high"
        desc = f"High missing value percentage: {missing_pct}% ({total_missing} of {total_cells} cells)."

    checks.append(_make_check(
        check_id="completeness_overall_missing",
        check_name="Overall Missing Values",
        category="completeness",
        status=status,
        severity=severity,
        description=desc,
        metric_value=missing_pct,
        metric_denominator=total_cells,
        recommendation="Review columns with high missing rates and consider imputation or removal." if missing_pct > 5.0 else None,
    ))

    # Check 2: Per-column missing values (flag columns with >20% missing)
    for col in df.columns:
        col_missing = int(df[col].isnull().sum())
        col_pct = _safe_float(col_missing / total_rows * 100) if total_rows > 0 else 0.0

        if col_pct > 50.0:
            checks.append(_make_check(
                check_id=f"completeness_column_missing_{col}",
                check_name=f"Column Missing Values: {col}",
                category="completeness",
                column=col,
                status="fail",
                severity="high",
                description=f"Column '{col}' has {col_pct}% missing values ({col_missing} of {total_rows} rows).",
                metric_value=col_pct,
                metric_denominator=total_rows,
                recommendation=f"Consider removing column '{col}' or investigating the data source.",
            ))
        elif col_pct > 20.0:
            checks.append(_make_check(
                check_id=f"completeness_column_missing_{col}",
                check_name=f"Column Missing Values: {col}",
                category="completeness",
                column=col,
                status="warning",
                severity="medium",
                description=f"Column '{col}' has {col_pct}% missing values ({col_missing} of {total_rows} rows).",
                metric_value=col_pct,
                metric_denominator=total_rows,
                recommendation=f"Review data source for column '{col}'. Consider imputation strategies.",
            ))

    # Check 3: All-null columns
    all_null_cols = [col for col in df.columns if df[col].isnull().all()]
    if all_null_cols:
        checks.append(_make_check(
            check_id="completeness_all_null_columns",
            check_name="All-Null Columns",
            category="completeness",
            status="fail",
            severity="high",
            description=f"{len(all_null_cols)} column(s) contain only null values: {', '.join(all_null_cols[:10])}.",
            metric_value=len(all_null_cols),
            metric_denominator=len(df.columns),
            recommendation="Remove all-null columns or investigate the data source.",
        ))

    # Check 4: Empty strings and whitespace
    for col in [c for c in df.columns if is_text(df[c])]:
        str_series = df[col].dropna().astype(str)
        if len(str_series) == 0:
            continue
        empty_count = int((str_series == "").sum())
        ws_count = int((str_series.str.strip() == "").sum())
        if ws_count > 0:
            checks.append(_make_check(
                check_id=f"completeness_empty_strings_{col}",
                check_name=f"Empty/Whitespace Values: {col}",
                category="completeness",
                column=col,
                status="warning",
                severity="low",
                description=f"Column '{col}' has {ws_count} empty or whitespace-only values ({empty_count} empty strings).",
                metric_value=ws_count,
                metric_denominator=len(str_series),
                recommendation="Trim whitespace and consider treating empty strings as missing values.",
            ))

    return checks


# ──────────────────────────────────────────────
# UNIQUENESS CHECKS
# ──────────────────────────────────────────────

def _check_uniqueness(df: pd.DataFrame) -> List[Dict[str, Any]]:
    """Evaluates duplicate rows and unique identifier candidates."""
    checks: List[Dict[str, Any]] = []
    total_rows = len(df)

    # Check 5: Duplicate rows
    try:
        dup_count = int(df.duplicated().sum())
        dup_pct = _safe_float(dup_count / total_rows * 100) if total_rows > 0 else 0.0
        if dup_count == 0:
            status, severity = "pass", "info"
            desc = "No duplicate rows detected."
        elif dup_pct < 5.0:
            status, severity = "warning", "low"
            desc = f"{dup_count} duplicate rows detected ({dup_pct}% of {total_rows} rows)."
        else:
            status, severity = "fail", "medium"
            desc = f"{dup_count} duplicate rows detected ({dup_pct}% of {total_rows} rows)."

        checks.append(_make_check(
            check_id="uniqueness_duplicate_rows",
            check_name="Duplicate Rows",
            category="uniqueness",
            status=status,
            severity=severity,
            description=desc,
            metric_value=dup_count,
            metric_denominator=total_rows,
            recommendation="Review and deduplicate if these are unintentional." if dup_count > 0 else None,
        ))
    except Exception as e:
        checks.append(_make_check(
            check_id="uniqueness_duplicate_rows",
            check_name="Duplicate Rows",
            category="uniqueness",
            status="error",
            severity="info",
            description=f"Could not check for duplicate rows: {str(e)[:200]}",
        ))

    # Check 6: Duplicate column names (already handled by Silver normalization, but check)
    col_names = list(df.columns)
    if len(col_names) != len(set(col_names)):
        from collections import Counter
        dupes = [name for name, cnt in Counter(col_names).items() if cnt > 1]
        checks.append(_make_check(
            check_id="uniqueness_duplicate_columns",
            check_name="Duplicate Column Names",
            category="uniqueness",
            status="fail",
            severity="high",
            description=f"Duplicate column names detected: {', '.join(dupes[:10])}.",
            metric_value=len(dupes),
            recommendation="Rename duplicate columns to avoid ambiguity.",
        ))
    else:
        checks.append(_make_check(
            check_id="uniqueness_duplicate_columns",
            check_name="Duplicate Column Names",
            category="uniqueness",
            status="pass",
            severity="info",
            description="All column names are unique.",
        ))

    # Check 7: Potential identifier columns (columns with all unique values)
    if total_rows > 1:
        for col in df.columns:
            nunique = df[col].nunique(dropna=True)
            non_null = df[col].notna().sum()
            if non_null > 0 and nunique == non_null and non_null == total_rows:
                checks.append(_make_check(
                    check_id=f"uniqueness_potential_id_{col}",
                    check_name=f"Potential Identifier: {col}",
                    category="uniqueness",
                    column=col,
                    status="pass",
                    severity="info",
                    description=f"Column '{col}' has all unique values ({nunique} distinct). Potential identifier column.",
                    metric_value=nunique,
                    metric_denominator=total_rows,
                ))

    return checks


# ──────────────────────────────────────────────
# VALIDITY CHECKS
# ──────────────────────────────────────────────

def _check_validity(df: pd.DataFrame) -> List[Dict[str, Any]]:
    """Checks for invalid type conversions and value issues."""
    checks: List[Dict[str, Any]] = []

    for col in df.columns:
        col_type = _classify_column_type(df[col])

        # Check 8: Numeric columns stored as text with conversion failures
        if col_type == "categorical":
            non_null = df[col].dropna()
            if len(non_null) > 0:
                numeric_check = pd.to_numeric(non_null, errors="coerce")
                valid_numeric = numeric_check.notna().sum()
                total = len(non_null)
                if 0 < valid_numeric < total:
                    fail_count = total - valid_numeric
                    pct = _safe_float(fail_count / total * 100)
                    if valid_numeric / total > 0.5:
                        # Majority numeric — likely a numeric column with invalid entries
                        checks.append(_make_check(
                            check_id=f"validity_mixed_numeric_{col}",
                            check_name=f"Potential Numeric Column with Invalid Values: {col}",
                            category="validity",
                            column=col,
                            status="warning",
                            severity="medium",
                            description=(
                                f"Column '{col}' appears numeric but {fail_count} of {total} "
                                f"non-null values ({pct}%) cannot be converted to numbers."
                            ),
                            metric_value=fail_count,
                            metric_denominator=total,
                            recommendation=f"Review non-numeric values in column '{col}'. Consider cleaning or type conversion.",
                        ))

        # Check 9: Mixed types within a column
        if col_type == "categorical" and is_text(df[col]):
            non_null = df[col].dropna()
            if len(non_null) > 10:
                types_seen = set()
                for val in non_null.head(200):
                    if isinstance(val, bool):
                        types_seen.add("bool")
                    elif isinstance(val, (int, float)):
                        types_seen.add("numeric")
                    elif isinstance(val, str):
                        types_seen.add("string")
                    else:
                        types_seen.add(type(val).__name__)
                if len(types_seen) > 1:
                    checks.append(_make_check(
                        check_id=f"validity_mixed_types_{col}",
                        check_name=f"Mixed Data Types: {col}",
                        category="validity",
                        column=col,
                        status="warning",
                        severity="medium",
                        description=f"Column '{col}' contains mixed data types: {', '.join(sorted(types_seen))}.",
                        recommendation="Standardize the column to a single data type.",
                    ))

    return checks


# ──────────────────────────────────────────────
# CONSISTENCY CHECKS
# ──────────────────────────────────────────────

def _check_consistency(df: pd.DataFrame) -> List[Dict[str, Any]]:
    """Checks for formatting inconsistencies."""
    checks: List[Dict[str, Any]] = []

    for col in [c for c in df.columns if is_text(df[c])]:
        non_null = df[col].dropna().astype(str)
        if len(non_null) < 2:
            continue

        # Check 10: Inconsistent whitespace / casing in categorical columns
        nunique_original = non_null.nunique()
        stripped_lower = non_null.str.strip().str.lower()
        nunique_normalized = stripped_lower.nunique()

        if nunique_normalized < nunique_original and nunique_original <= settings.PROFILING_MAX_CATEGORIES:
            diff = nunique_original - nunique_normalized
            checks.append(_make_check(
                check_id=f"consistency_whitespace_casing_{col}",
                check_name=f"Inconsistent Whitespace/Casing: {col}",
                category="consistency",
                column=col,
                status="warning",
                severity="low",
                description=(
                    f"Column '{col}' has {nunique_original} distinct values that reduce to "
                    f"{nunique_normalized} after trimming whitespace and normalizing case "
                    f"({diff} potential duplicates)."
                ),
                metric_value=diff,
                metric_denominator=nunique_original,
                recommendation="Standardize values by trimming whitespace and normalizing case.",
            ))

    return checks


# ──────────────────────────────────────────────
# OUTLIER & DISTRIBUTION CHECKS
# ──────────────────────────────────────────────

def _check_outliers_and_distribution(df: pd.DataFrame) -> List[Dict[str, Any]]:
    """Checks for outliers, constant columns, and imbalanced distributions."""
    checks: List[Dict[str, Any]] = []
    total_rows = len(df)

    for col in df.columns:
        col_type = _classify_column_type(df[col])

        # Check 11: Constant or near-constant columns
        nunique = df[col].nunique(dropna=True)
        if nunique == 0:
            checks.append(_make_check(
                check_id=f"distribution_constant_{col}",
                check_name=f"Constant Column: {col}",
                category="distribution",
                column=col,
                status="warning",
                severity="medium",
                description=f"Column '{col}' has no distinct non-null values (entirely null or empty).",
                metric_value=0,
                recommendation="Consider removing this column as it provides no analytical value.",
            ))
        elif nunique == 1:
            checks.append(_make_check(
                check_id=f"distribution_constant_{col}",
                check_name=f"Constant Column: {col}",
                category="distribution",
                column=col,
                status="warning",
                severity="medium",
                description=f"Column '{col}' contains only a single unique value.",
                metric_value=1,
                recommendation="Consider removing constant columns as they provide no variance.",
            ))

        # Check 12: Numeric outliers (IQR method)
        if col_type == "numeric":
            numeric_vals = pd.to_numeric(df[col], errors="coerce").replace([np.inf, -np.inf], np.nan).dropna()
            if len(numeric_vals) >= 4:
                q1 = float(numeric_vals.quantile(0.25))
                q3 = float(numeric_vals.quantile(0.75))
                iqr = q3 - q1
                if iqr > 0:
                    lower = q1 - 1.5 * iqr
                    upper = q3 + 1.5 * iqr
                    outlier_count = int(((numeric_vals < lower) | (numeric_vals > upper)).sum())
                    outlier_pct = _safe_float(outlier_count / len(numeric_vals) * 100)
                    if outlier_count > 0:
                        severity = "high" if outlier_pct > 10 else "medium" if outlier_pct > 5 else "low"
                        checks.append(_make_check(
                            check_id=f"outliers_iqr_{col}",
                            check_name=f"Numeric Outliers (IQR): {col}",
                            category="outliers",
                            column=col,
                            status="warning",
                            severity=severity,
                            description=(
                                f"Column '{col}' has {outlier_count} potential outliers ({outlier_pct}%) "
                                f"using the IQR method (values below {_safe_float(lower)} or above {_safe_float(upper)})."
                            ),
                            metric_value=outlier_count,
                            metric_denominator=len(numeric_vals),
                            recommendation="Review outliers to determine if they are data errors or genuine extreme values.",
                        ))

        # Check 13: Highly imbalanced categorical columns
        if col_type == "categorical" and nunique >= 2:
            value_counts = df[col].value_counts(dropna=True)
            if len(value_counts) > 0:
                top_freq = value_counts.iloc[0]
                non_null_total = int(df[col].notna().sum())
                dominance = _safe_float(top_freq / non_null_total * 100) if non_null_total > 0 else 0
                if dominance and dominance > 95.0:
                    checks.append(_make_check(
                        check_id=f"outliers_imbalanced_{col}",
                        check_name=f"Highly Imbalanced Distribution: {col}",
                        category="outliers",
                        column=col,
                        status="warning",
                        severity="low",
                        description=(
                            f"Column '{col}' is highly imbalanced: the most frequent value "
                            f"represents {dominance}% of non-null values."
                        ),
                        metric_value=dominance,
                        metric_denominator=non_null_total,
                        recommendation="Review if this imbalance is expected or indicates data quality issues.",
                    ))

    return checks


# ──────────────────────────────────────────────
# MAIN ENTRY POINT
# ──────────────────────────────────────────────

def run_quality_checks(
    dataset: Dataset,
    categories: Optional[List[str]] = None,
    storage: Optional[BaseStorageService] = None,
) -> Dict[str, Any]:
    """
    Runs data quality assessment on a dataset.

    Args:
        dataset: The Dataset model instance.
        categories: Optional list of check categories to run.
                   Valid: 'completeness', 'uniqueness', 'validity', 'consistency', 'outliers'.
                   If None, runs all categories.
        storage: Optional storage service override.

    Returns:
        Structured quality assessment result dictionary.

    Raises:
        ValueError: If the dataset cannot be assessed.
    """
    start_time = time.time()
    all_categories = {"completeness", "uniqueness", "validity", "consistency", "outliers"}

    if categories:
        selected = set(c.lower().strip() for c in categories)
        invalid = selected - all_categories
        if invalid:
            raise ValueError(f"Invalid quality check categories: {', '.join(invalid)}. Valid: {', '.join(sorted(all_categories))}")
    else:
        selected = all_categories

    # Load data
    parquet_path = _get_silver_parquet_path(dataset, storage)
    if parquet_path is None:
        raise ValueError(
            f"No Silver Parquet artifact found for dataset {dataset.id}. "
            f"Quality assessment requires a successfully processed dataset."
        )

    df, is_sampled, sample_size = _load_dataframe(parquet_path)
    warnings_list: List[str] = []
    if is_sampled:
        warnings_list.append(
            f"Quality checks are based on a sample of {sample_size} rows from "
            f"{dataset.row_count} total. Some checks may not detect rare issues."
        )

    if len(df) == 0:
        return {
            "total_checks": 0,
            "passed": 0,
            "warnings": 0,
            "failed": 0,
            "not_applicable": 0,
            "checks": [],
            "is_sampled": False,
            "sample_size": None,
            "analysis_warnings": ["Dataset is empty (0 rows). No quality checks applicable."],
        }

    # Run selected check categories
    all_checks: List[Dict[str, Any]] = []

    if "completeness" in selected:
        all_checks.extend(_check_completeness(df))
    if "uniqueness" in selected:
        all_checks.extend(_check_uniqueness(df))
    if "validity" in selected:
        all_checks.extend(_check_validity(df))
    if "consistency" in selected:
        all_checks.extend(_check_consistency(df))
    if "outliers" in selected:
        all_checks.extend(_check_outliers_and_distribution(df))

    # Aggregate counts
    passed = sum(1 for c in all_checks if c["status"] == "pass")
    warns = sum(1 for c in all_checks if c["status"] == "warning")
    failed = sum(1 for c in all_checks if c["status"] == "fail")
    na_count = sum(1 for c in all_checks if c["status"] == "not_applicable")

    duration = round(time.time() - start_time, 3)

    return {
        "total_checks": len(all_checks),
        "passed": passed,
        "warnings": warns,
        "failed": failed,
        "not_applicable": na_count,
        "checks": all_checks,
        "quality": score_quality(df),
        "is_sampled": is_sampled,
        "sample_size": sample_size,
        "duration_seconds": duration,
        "analysis_warnings": warnings_list,
    }


# Alias for backward/forward compatibility
assess_data_quality = run_quality_checks
