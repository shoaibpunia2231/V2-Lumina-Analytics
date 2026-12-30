"""
The processing behind each workflow phase.

Every phase function runs real work through the existing engines and returns a PhaseOutcome:
the checks that decide between Passed and Failed, references to what it stored, and the
section it contributes to the executive summary. A phase that does not apply raises SkipPhase.
"""
import asyncio
import io
import uuid
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Callable, Dict, List, Optional

import numpy as np
import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.analysis import AnalysisResult, AnalysisStatus, AnalysisType
from app.db.models.anomaly import AnomalyAlgorithm, AnomalyDetectionRun, AnomalyResultRecord, AnomalyRunStatus
from app.db.models.dataset import Dataset
from app.db.models.forecast import ForecastAlgorithm, ForecastResultRecord, ForecastRun, ForecastRunStatus
from app.db.models.ml import ModelTrainingRun, TaskType, TrainingRunStatus
from app.db.models.workflow import WorkflowExecution, WorkflowPhase
from app.services.ai.insights_service import DatasetInsightsService
from app.services.anomaly.engine import execute_anomaly_detection
from app.services.anomaly.validator import inspect_dataset_anomaly_schema
from app.services.billing.usage_service import UsageMeteringService
from app.services.dtypes import is_identifier, is_text
from app.services.eda_service import run_eda
from app.services.forecasting.engine import execute_forecasting
from app.services.latest_results import cv_score, model_evaluation, ranked_models
from app.services.ml.preprocessor import build_preprocessing_pipeline, extract_transformed_feature_names
from app.services.ml.trainer import execute_automl_training
from app.services.ml.validator import validate_ml_training_request
from app.services.profiling_service import _load_dataframe, get_analysis_artifact
from app.services.quality_scoring import score_quality
from app.services.quality_service import run_quality_checks
from app.services.reports.data_collector import (
    ReportDataBundle,
    _compute_dataframe_analytics,
    describe_contributions,
)
from app.services.statistics.engine import run_statistical_analysis
from app.services.statistics.multiple_testing import adjust_p_values
from app.services.storage import get_storage_service
from app.services.value_repair import ambiguous_dates, junk_rows, text_to_date, text_to_number

DEFAULT_CONTAMINATION = 0.05
MAX_TESTS = 6


class SkipPhase(Exception):
    """The phase does not apply to this dataset or was not configured."""


class PhaseError(ValueError):
    """The phase could not produce a usable result; the message is shown to the user."""


@dataclass
class PhaseOutcome:
    checks: List[Dict[str, Any]] = field(default_factory=list)
    refs: Dict[str, Any] = field(default_factory=dict)
    section: Dict[str, Any] = field(default_factory=dict)

    def check(self, name: str, passed: bool, detail: str, *, blocking: bool = True) -> None:
        """Record a check. A blocking check that does not pass fails the phase."""
        self.checks.append(
            {"name": name, "passed": bool(passed), "blocking": blocking, "detail": detail}
        )


@dataclass
class PhaseContext:
    db: Session
    execution: WorkflowExecution
    dataset: Dataset
    user_id: Optional[uuid.UUID]
    # Output references and sections of phases that passed earlier in this execution.
    refs: Dict[str, Dict[str, Any]]
    sections: Dict[str, Dict[str, Any]]
    _frame: Optional[pd.DataFrame] = None

    @property
    def config(self) -> Dict[str, Any]:
        return self.execution.config or {}

    def source_frame(self) -> pd.DataFrame:
        artifact = get_analysis_artifact(self.dataset)
        if artifact is None:
            raise PhaseError("The dataset has no processed data file. Upload the file again.")
        return pd.read_parquet(get_storage_service().get_local_path(artifact.storage_key))

    def cleaned_frame(self) -> pd.DataFrame:
        """The output of the cleaning phase; callers must not modify it."""
        if self._frame is None:
            # Same deterministic sample that the engines take from very large files.
            self._frame, _, _ = _load_dataframe(cleaned_path(self.refs))
        return self._frame


def cleaned_path(refs: Dict[str, Dict[str, Any]]):
    """Path of the cleaned file, after confirming it is the file the cleaning phase wrote."""
    ref = refs[WorkflowPhase.CLEANING]
    storage = get_storage_service()
    if not storage.exists(ref["storage_key"]) or storage.get_checksum(ref["storage_key"]) != ref["checksum"]:
        raise PhaseError("The cleaned data file is missing or was changed. Retry the cleaning phase.")
    return storage.get_local_path(ref["storage_key"])


def _finite(*values: Any) -> bool:
    return all(v is not None and np.isfinite(float(v)) for v in values)


def _numeric_columns(df: pd.DataFrame) -> List[str]:
    return [
        str(c) for c in df.columns
        if pd.api.types.is_numeric_dtype(df[c]) and not pd.api.types.is_bool_dtype(df[c])
        and not is_identifier(df[c]) and df[c].nunique() > 1
    ]


def _group_columns(df: pd.DataFrame) -> List[str]:
    """Category columns with 2 to 10 groups that all have at least 5 rows."""
    found = []
    for c in df.columns:
        if (is_text(df[c]) or pd.api.types.is_bool_dtype(df[c])) and 2 <= df[c].nunique() <= 10:
            if df[c].value_counts().min() >= 5:
                found.append(str(c))
    return found


# --- 1. Ingestion ---------------------------------------------------------------------------

def run_ingestion(ctx: PhaseContext) -> PhaseOutcome:
    dataset, out = ctx.dataset, PhaseOutcome()
    artifact = get_analysis_artifact(dataset)
    if artifact is None:
        raise PhaseError("The dataset has no processed data file. Upload the file again.")
    storage = get_storage_service()
    exists = storage.exists(artifact.storage_key)
    out.check("Data file present", exists, "The processed data file is in storage." if exists else "The data file is missing.")
    if not exists:
        return out
    intact = storage.get_checksum(artifact.storage_key) == ctx.execution.dataset_fingerprint
    out.check("File integrity", intact, "SHA-256 checksum matches." if intact else "The file changed after it was stored.")
    df = ctx.source_frame()
    rows, columns = df.shape
    out.check("Contains data", rows > 0 and columns > 0, f"{rows:,} rows and {columns} columns were read.")
    if dataset.row_count is not None:
        out.check("Row count", rows == dataset.row_count, f"{rows:,} rows read, {dataset.row_count:,} recorded at upload.")
    out.check("Unique column names", df.columns.is_unique, "No column name appears twice.")

    kinds = {"numeric": 0, "text": 0, "date": 0, "boolean": 0}
    column_list = []
    for c in df.columns:
        kind = (
            "boolean" if pd.api.types.is_bool_dtype(df[c])
            else "numeric" if pd.api.types.is_numeric_dtype(df[c])
            else "date" if pd.api.types.is_datetime64_any_dtype(df[c]) or df[c].dropna().map(lambda v: isinstance(v, date)).all()
            else "text"
        )
        kinds[kind] += 1
        column_list.append({"column": str(c), "kind": kind, "distinct": int(df[c].astype(str).nunique())})
    out.refs = {"artifact_id": str(artifact.id), "rows": rows, "columns": columns}
    out.section = {
        "name": dataset.display_name,
        "file_name": dataset.original_filename,
        "file_format": dataset.file_format,
        "file_size_bytes": dataset.file_size_bytes,
        "uploaded_at": dataset.created_at.isoformat() if dataset.created_at else None,
        "rows": rows,
        "columns": columns,
        "column_kinds": kinds,
        "column_list": column_list[:100],
    }
    return out


# --- 2. Validation --------------------------------------------------------------------------

def run_validation(ctx: PhaseContext) -> PhaseOutcome:
    df, out = ctx.source_frame(), PhaseOutcome()
    score = score_quality(df)
    report = run_quality_checks(ctx.dataset)
    record = AnalysisResult(
        dataset_id=ctx.dataset.id, workspace_id=ctx.dataset.workspace_id, created_by_id=ctx.user_id,
        analysis_type=AnalysisType.QUALITY, status=AnalysisStatus.COMPLETED,
        dataset_version=ctx.execution.dataset_version, config={"workflow_execution_id": str(ctx.execution.id)},
        result=json_safe(report), warnings=json_safe(report.get("warnings") or []),
    )
    ctx.db.add(record)
    ctx.db.flush()

    out.check("Enough rows", len(df) >= 10, f"{len(df):,} rows; at least 10 are needed for the analysis.")
    usable = [c for c in df.columns if df[c].notna().any()]
    out.check("Usable columns", len(usable) > 0, f"{len(usable)} of {len(df.columns)} columns contain values.")
    recount = int(sum(c["missing_count"] for c in score["columns"]))
    out.check("Missing values reconciled", recount == score["missing_cells"], f"{recount:,} missing cells, same in total and per column.")
    out.check("No missing values", score["missing_cells"] == 0, f"{score['missing_cells']:,} missing cells ({score['missing_pct']}%).", blocking=False)
    out.check("No duplicate rows", score["duplicate_rows"] == 0, f"{score['duplicate_rows']:,} duplicate rows ({score['duplicate_pct']}%).", blocking=False)
    out.refs = {"analysis_id": str(record.id)}
    out.section = score
    return out


# --- 3. Cleaning ----------------------------------------------------------------------------

def clean_frame(df: pd.DataFrame) -> tuple:
    """Apply the documented cleaning steps and list what each of them changed."""
    df = df.copy()
    steps: List[Dict[str, Any]] = []

    def note(name: str, count: int, unit: str, detail: str) -> None:
        steps.append({"operation": name, "count": int(count), "unit": unit, "detail": detail})

    # Junk goes first: one stray row is enough to hide the real type of every column.
    junk = junk_rows(df)
    df = df[~junk].reset_index(drop=True)
    trimmed = blanks = infinite = unreadable = placeholders = 0
    dates: List[str] = []
    numbers: List[str] = []
    unclear: List[str] = []
    lossy: List[str] = []
    for position, name in enumerate(df.columns):
        column = df.iloc[:, position]
        if is_text(column):
            is_str = column.map(lambda v: isinstance(v, str)).astype(bool)
            stripped = column.astype(object).where(~is_str, column.astype(object).map(lambda v: v.strip() if isinstance(v, str) else v))
            trimmed += int((stripped[is_str] != column.astype(object)[is_str]).sum())
            blank = is_str & (stripped == "")
            blanks += int(blank.sum())
            stripped = stripped.mask(blank, None)
            present = stripped.dropna()
            if len(present) and present.map(lambda v: isinstance(v, date)).all():
                # Parquet returns pure dates as Python objects; turn them into a date column.
                stripped, present = pd.to_datetime(stripped), present.iloc[:0]
            if len(present) and is_str.sum() >= len(present) and present.astype(str).str.match(r"^\d{4}-\d{2}-\d{2}").all():
                try:
                    parsed = pd.to_datetime(stripped, errors="coerce", format="ISO8601")
                except (ValueError, TypeError):
                    parsed = None
                if parsed is not None and parsed.notna().sum() == len(present):
                    stripped = parsed
                    dates.append(str(name))
            if not pd.api.types.is_datetime64_any_dtype(stripped):
                stripped = stripped.astype(column.dtype)
                number = text_to_number(stripped)
                repair = number or text_to_date(stripped)
                if repair:
                    stripped = repair.values
                    (numbers if number else dates).append(str(name))
                    unreadable, placeholders = unreadable + repair.unreadable, placeholders + repair.placeholders
                    if repair.unreadable:
                        lossy.append(f"{name} ({repair.unreadable:,})")
                elif ambiguous_dates(stripped):
                    unclear.append(str(name))
            df.isetitem(position, stripped)
        elif pd.api.types.is_float_dtype(column):
            bad = np.isinf(column.to_numpy(dtype=float, na_value=np.nan))
            if bad.any():
                infinite += int(bad.sum())
                df.isetitem(position, column.mask(bad))
    def named(label: str, names: List[str]) -> str:
        return f" {label}: {', '.join(names[:10])}{' and others' if len(names) > 10 else ''}." if names else ""

    note("Remove junk rows", int(junk.sum()), "rows", "Repeated header rows, and rows with one word in every column where numbers or dates belong.")
    note("Trim text", trimmed, "values", "Removed spaces at the start and end of text values.")
    note("Blank text to missing", blanks, "values", "Empty text is treated as a missing value.")
    note("Infinite numbers to missing", infinite, "values", "Infinite numbers cannot be analysed.")
    note("Text to number", len(numbers), "columns", "Columns whose text can be read as numbers in at least 95% of the rows." + named("Converted", numbers))
    note("Text to date", len(dates), "columns", "Columns whose text can be read as dates in at least 95% of the rows." + named("Converted", dates)
         + named("Kept as text because day and month cannot be told apart", unclear))
    note("Placeholders to missing", placeholders, "values", "Entries such as N/A or a dash in number and date columns.")
    note("Unreadable values to missing", unreadable, "values", "Entries in number and date columns that are neither a number nor a date." + named("Affected", lossy))
    empty = [c for c in df.columns if df[c].isna().all()]
    df = df.drop(columns=empty)
    note("Drop empty columns", len(empty), "columns", "Columns without any value." + (f" Dropped: {', '.join(map(str, empty[:10]))}." if empty else ""))
    duplicate = df.duplicated()
    df = df[~duplicate].reset_index(drop=True)
    note("Remove duplicate rows", int(duplicate.sum()), "rows", "Kept the first of each set of identical rows.")
    return df, steps


def run_cleaning(ctx: PhaseContext) -> PhaseOutcome:
    raw, out = ctx.source_frame(), PhaseOutcome()
    df, steps = clean_frame(raw)
    counts = {step["operation"]: step["count"] for step in steps}
    key = f"workspaces/{ctx.dataset.workspace_id}/datasets/{ctx.dataset.id}/workflow/{ctx.execution.id}/cleaned.parquet"
    buffer = io.BytesIO()
    df.to_parquet(buffer, engine="pyarrow", index=False)
    storage = get_storage_service()
    _, checksum = storage.save_bytes(buffer.getvalue(), key)
    stored = pd.read_parquet(storage.get_local_path(key))

    junk, removed = counts["Remove junk rows"], counts["Remove duplicate rows"]
    out.check("Rows accounted for", len(df) == len(raw) - junk - removed, f"{len(raw):,} rows in, {junk:,} junk rows and {removed:,} duplicates removed, {len(df):,} rows out.")
    out.check("Rows remain", len(df) >= 10, f"{len(df):,} rows remain; at least 10 are needed.")
    out.check("No duplicates left", not df.duplicated().any(), "The cleaned data has no identical rows.")
    lost = int(raw.isna().sum().sum()) + sum(count for name, count in counts.items() if name.endswith("to missing"))
    kept_missing = int(df.isna().sum().sum())
    out.check("No values lost", kept_missing <= lost, f"{kept_missing:,} missing cells after cleaning, at most {lost:,} expected.")
    out.check("Stored file readable", stored.shape == df.shape, "The cleaned file was read back with the same size.")
    ctx._frame = None
    out.refs = {"storage_key": key, "checksum": checksum, "rows": len(df), "columns": len(df.columns)}
    out.section = {
        "steps": steps,
        "rows_before": len(raw),
        "rows_after": len(df),
        "columns_before": len(raw.columns),
        "columns_after": len(df.columns),
        "quality_after": score_quality(df),
        "note": "Missing values are kept as missing. Only model training fills them, using training data only.",
    }
    return out


# --- 4. EDA ---------------------------------------------------------------------------------

def run_eda_phase(ctx: PhaseContext) -> PhaseOutcome:
    df, out = ctx.cleaned_frame(), PhaseOutcome()
    report = run_eda(ctx.dataset, "summary")
    record = AnalysisResult(
        dataset_id=ctx.dataset.id, workspace_id=ctx.dataset.workspace_id, created_by_id=ctx.user_id,
        analysis_type=AnalysisType.EDA, status=AnalysisStatus.COMPLETED,
        dataset_version=ctx.execution.dataset_version,
        config={"analysis_type": "summary", "workflow_execution_id": str(ctx.execution.id)},
        result=json_safe(report), warnings=json_safe(report.get("warnings") or []),
    )
    ctx.db.add(record)
    ctx.db.flush()

    described = df[[c for c in df.columns if not is_identifier(df[c])]]
    bundle = ReportDataBundle()
    _compute_dataframe_analytics(described, bundle)
    dates = [str(c) for c in described.columns if pd.api.types.is_datetime64_any_dtype(described[c])]
    categories = [c for c in bundle.categorical_stats if c["column"] not in dates and c["unique_count"] <= 100]
    for h in bundle.histograms:
        expected = int(np.isfinite(pd.to_numeric(df[h["column"]], errors="coerce").to_numpy(dtype=float, na_value=np.nan)).sum())
        out.check(f"Histogram of {h['column']}", sum(h["counts"]) == expected, f"Bars add up to {sum(h['counts']):,} of {expected:,} values.")
    failed = [w for w in report.get("warnings") or [] if w.startswith("Could not compute")]
    out.check("All charts calculated", not failed, failed[0] if failed else f"{len(report['charts'])} charts were calculated.")
    out.check("Something to explore", bool(bundle.histograms or categories), f"{len(bundle.histograms)} numeric and {len(categories)} category distributions.")

    ranges = []
    for name in dates:
        values = df[name].dropna()
        if len(values):
            ranges.append({"column": name, "start": values.min().isoformat(), "end": values.max().isoformat()})
    out.refs = {"analysis_id": str(record.id)}
    out.section = {
        "histograms": bundle.histograms,
        "categories": categories[:4],
        "correlation": bundle.correlation_matrix,
        "date_ranges": ranges,
    }
    return out


# --- 5. Statistics --------------------------------------------------------------------------

def _statistic(ctx: PhaseContext, category: str, params: Dict[str, Any], refs: List[str]) -> Dict[str, Any]:
    record = run_statistical_analysis(ctx.dataset, category, params, ctx.db, ctx.user_id)
    if record.status != AnalysisStatus.COMPLETED:
        raise PhaseError(f"The {category.replace('_', ' ')} calculation failed: {record.error_message}")
    refs.append(str(record.id))
    return record.result


def run_statistics(ctx: PhaseContext) -> PhaseOutcome:
    df, out = ctx.cleaned_frame(), PhaseOutcome()
    numeric, groups = _numeric_columns(df)[:15], _group_columns(df)
    refs: List[str] = []
    if not numeric:
        raise SkipPhase("The dataset has no numeric columns with varying values.")

    summary = _statistic(ctx, "descriptive", {"columns": numeric}, refs)["columns"]
    descriptive = []
    for name in numeric:
        s = summary[name]
        p = s["percentiles"]
        ordered = _finite(s["min"], s["q1"], s["median"], s["q3"], s["max"]) and s["min"] <= s["q1"] <= s["median"] <= s["q3"] <= s["max"]
        # Independent recalculation guards against reading the wrong column or rows.
        agrees = np.isclose(float(df[name].mean()), s["mean"], rtol=1e-4, atol=1e-5) and s["valid_count"] == int(df[name].notna().sum())
        out.check(f"Statistics of {name}", ordered and agrees, "Order of percentiles and recalculated mean agree." if ordered and agrees else "The values are inconsistent.")
        descriptive.append({
            "column": name, "count": s["valid_count"], "missing": s["missing_count"], "mean": s["mean"], "median": s["median"],
            "std": s["std"], "min": s["min"], "p5": p.get("p5"), "p25": s["q1"], "p75": s["q3"], "p95": p.get("p95"), "max": s["max"],
        })

    intervals = []
    for name in numeric[:6]:
        ci = _statistic(ctx, "confidence_interval", {"column": name}, refs)
        ok = _finite(ci["lower_bound"], ci["upper_bound"], ci["estimate"]) and ci["lower_bound"] <= ci["estimate"] <= ci["upper_bound"]
        out.check(f"Interval of {name}", ok, "The mean lies inside its 95% confidence interval.")
        intervals.append({"column": name, "mean": ci["estimate"], "lower": ci["lower_bound"], "upper": ci["upper_bound"], "count": ci["sample_size"]})

    correlations = []
    if len(numeric) >= 2:
        pairs = [p for p in _statistic(ctx, "correlation", {"columns": numeric}, refs)["pairs"] if p["coefficient"] is not None]
        adjusted = adjust_p_values([p["p_value"] for p in pairs], "holm")
        out.check("Correlations in range", all(-1 <= p["coefficient"] <= 1 for p in pairs), f"{len(pairs)} coefficients lie between -1 and 1.")
        for p, p_adjusted in zip(pairs, adjusted):
            interval = p.get("confidence_interval") or {}
            correlations.append({
                "column_1": p["column_x"], "column_2": p["column_y"], "r": p["coefficient"], "p_value": p["p_value"], "p_adjusted": p_adjusted,
                "lower": interval.get("lower_bound"), "upper": interval.get("upper_bound"), "count": p["sample_size"],
            })
        correlations.sort(key=lambda item: abs(item["r"]), reverse=True)

    target = ctx.config.get("target_column")
    if target in numeric:
        combinations = [(target, g) for g in groups] + [(n, g) for g in groups for n in numeric if n != target]
    elif target in groups:
        combinations = [(n, target) for n in numeric] + [(n, g) for g in groups if g != target for n in numeric]
    else:
        combinations = [(n, g) for g in groups for n in numeric]
    tests = []
    for value, group in combinations[:MAX_TESTS]:
        result = _statistic(ctx, "group_comparison", {"value_column": value, "group_column": group}, refs)
        omnibus = result["omnibus_test"]
        if omnibus.get("p_value") is None:
            continue
        effect = omnibus.get("effect_size") or {}
        tests.append({
            "value_column": value, "group_column": group, "test": omnibus["test_name"], "statistic": omnibus.get("test_statistic"),
            "p_value": omnibus["p_value"], "effect_name": effect.get("name"), "effect_size": effect.get("value"),
            "hypothesis": omnibus.get("null_hypothesis"),
        })
    for test, p_adjusted in zip(tests, adjust_p_values([t["p_value"] for t in tests], "holm")):
        test["p_adjusted"] = p_adjusted
    out.check("P-values in range", all(0 <= t["p_value"] <= 1 for t in tests), f"{len(tests)} group comparisons were tested.")
    out.refs = {"analysis_ids": refs}
    out.section = {
        "descriptive": descriptive, "intervals": intervals, "correlations": correlations[:15], "correlations_total": len(correlations),
        "tests": tests, "significance_level": 0.05,
        "note": "P-values are adjusted for the number of tests with the Holm method. Group comparisons are limited to "
                f"{MAX_TESTS}; tests assume that rows are independent of each other.",
    }
    return out


# --- 6. Feature engineering -----------------------------------------------------------------

def _ml_columns(ctx: PhaseContext) -> Dict[str, Any]:
    target = ctx.config.get("target_column")
    if not target:
        raise SkipPhase("No target column was selected, so no model was requested.")
    df = ctx.cleaned_frame()
    if target not in df.columns:
        raise PhaseError(f"The target column '{target}' is not in the cleaned data.")
    result = validate_ml_training_request(
        df=df, target_column=target, task_type=ctx.config.get("task_type"), test_size=0.2, cv_folds=ctx.config["cv_folds"],
    )
    if not result["is_valid"]:
        raise PhaseError(" ".join(result["errors"]))
    return result


def run_feature_engineering(ctx: PhaseContext) -> PhaseOutcome:
    validated, df, out = _ml_columns(ctx), ctx.cleaned_frame(), PhaseOutcome()
    target, features = ctx.config["target_column"], validated["validated_features"]
    rows = df[df[target].notna()]
    numeric = [c for c in features if pd.api.types.is_numeric_dtype(df[c]) and not pd.api.types.is_bool_dtype(df[c])]
    categorical = [c for c in features if c not in numeric]
    pipeline = build_preprocessing_pipeline(numeric, categorical)
    matrix = np.asarray(pipeline.fit_transform(rows[features]), dtype=float)
    names = extract_transformed_feature_names(pipeline, numeric, categorical)
    out.check("Rows kept", matrix.shape[0] == len(rows), f"{matrix.shape[0]:,} rows with a known target.")
    out.check("Complete numeric matrix", bool(np.isfinite(matrix).all()), f"{matrix.shape[1]} model inputs without missing or infinite values.")
    out.check("Inputs named", len(names) == matrix.shape[1], "Every model input can be traced to its column.")
    out.check("Target not among inputs", target not in features, f"'{target}' is not used as an input.")
    leaks = [w for w in validated["warnings"] if "leak" in w.lower()]
    out.check("No obvious target leakage", not leaks, " ".join(leaks) or "No input is a near copy of the target.", blocking=False)
    out.refs = {"features": features, "inputs": len(names), "task_type": validated["resolved_task_type"]}
    out.section = {
        "target_column": target, "numeric": numeric, "categorical": categorical, "input_count": len(names),
        "excluded": [str(c) for c in df.columns if c not in features and c != target],
        "warnings": validated["warnings"],
        "steps": [
            "Numeric columns: missing values filled with the median, then scaled to mean 0 and standard deviation 1.",
            "Category columns: missing values filled with the most frequent value, then one input per category.",
            "During training these steps are fitted on training data only.",
        ],
    }
    return out


# --- 7. Machine learning --------------------------------------------------------------------

def run_machine_learning(ctx: PhaseContext) -> PhaseOutcome:
    db, out = ctx.db, PhaseOutcome()
    validated = _ml_columns(ctx)
    run = ModelTrainingRun(
        workspace_id=ctx.dataset.workspace_id, dataset_id=ctx.dataset.id, dataset_version=ctx.execution.dataset_version,
        created_by_id=ctx.user_id, task_type=validated["resolved_task_type"], target_column=ctx.config["target_column"],
        feature_configuration={"included_features": validated["validated_features"], "excluded_features": None},
        split_configuration={"test_size": 0.2, "random_seed": 42},
        evaluation_configuration={"cv_folds": ctx.config["cv_folds"], "primary_metric": None, "enable_tuning": False, "algorithms": None},
        status=TrainingRunStatus.QUEUED, progress=0.0,
    )
    db.add(run)
    db.commit()
    execute_automl_training(db=db, training_run=run, dataset=ctx.dataset, user_id=ctx.user_id)
    models = ranked_models(db, run)
    scored = [m for m in models if cv_score(m) is not None]
    recommended = [m for m in models if m.is_recommended]
    out.check("Training finished", run.status == TrainingRunStatus.COMPLETED, f"Status: {run.status}.")
    out.check("Models compared", len(scored) >= 1, f"{len(scored)} of {len(models)} algorithms have a cross-validation score.")
    out.check("One model selected", len(recommended) == 1, "Exactly one model is marked as best.")
    best_first = bool(scored) and scored[0].is_recommended and cv_score(scored[0]) == max(cv_score(m) for m in scored)
    out.check("Best score selected", best_first, "The selected model has the highest cross-validation score.")
    out.refs = {"training_run_id": str(run.id), "model_ids": [str(m.id) for m in models]}
    out.section = {
        "task_type": run.task_type, "target_column": run.target_column, "features": validated["validated_features"],
        "cv_metric": (scored[0].validation_metrics or {}).get("metric") if scored else None,
        "models": [
            {
                "algorithm": m.algorithm, "name": m.model_name, "cv_score": cv_score(m), "cv_std": (m.validation_metrics or {}).get("std_score"),
                "seconds": m.training_duration_seconds, "selected": m.is_recommended,
            }
            for m in models
        ],
        "importance": (scored[0].feature_importance or [])[:12] if scored else [],
    }
    return out


# --- 8. Model evaluation --------------------------------------------------------------------

CLASSIFICATION_METRICS = ("accuracy", "precision_macro", "recall_macro", "f1_macro", "roc_auc")
REGRESSION_METRICS = ("mae", "mse", "rmse", "r2", "mape")


def run_model_evaluation(ctx: PhaseContext) -> PhaseOutcome:
    refs = ctx.refs.get(WorkflowPhase.MACHINE_LEARNING)
    if refs is None:
        raise SkipPhase("No model was trained.")
    db, out = ctx.db, PhaseOutcome()
    run = db.get(ModelTrainingRun, uuid.UUID(refs["training_run_id"]))
    best = ranked_models(db, run)[0]
    evaluation = model_evaluation(db, best)
    if evaluation is None:
        raise PhaseError("The selected model has no evaluation on held-out data.")
    metrics, diagnostics = evaluation.metrics or {}, evaluation.diagnostic_data or {}
    section: Dict[str, Any] = {
        "algorithm": best.algorithm, "name": best.model_name, "task_type": run.task_type,
        "warnings": list(evaluation.warnings or []), "split": "80% training, 20% held-out test data",
    }
    if run.task_type == TaskType.CLASSIFICATION:
        section["metrics"] = {k: metrics.get(k) for k in CLASSIFICATION_METRICS}
        required = [metrics.get(k) for k in CLASSIFICATION_METRICS if k != "roc_auc"]
        out.check("Metrics in range", _finite(*required) and all(0 <= v <= 1 for v in required), "Accuracy, precision, recall and F1 lie between 0 and 1.")
        matrix = np.asarray(diagnostics.get("confusion_matrix") or [[0]])
        total = int(matrix.sum())
        accuracy = float(np.trace(matrix) / total) if total else 0.0
        out.check("Confusion matrix agrees", total > 0 and abs(accuracy - (metrics.get("accuracy") or 0)) < 0.001, f"{total:,} test rows; accuracy recalculated from the matrix is {accuracy:.4f}.")
        baseline = float(matrix.sum(axis=1).max() / total) if total else 0.0
        section["baseline"] = {"name": "Always predict the most frequent class", "metric": "accuracy", "value": round(baseline, 4)}
        better = accuracy > baseline
        section.update(confusion_matrix=matrix.tolist(), classes=diagnostics.get("classes"), roc_curve=diagnostics.get("roc_curve"), test_rows=total)
    else:
        section["metrics"] = {k: metrics.get(k) for k in REGRESSION_METRICS}
        out.check("Metrics are numbers", _finite(*(metrics.get(k) for k in ("mae", "mse", "rmse", "r2"))), "MAE, MSE, RMSE and R² were calculated.")
        consistent = _finite(metrics.get("mae"), metrics.get("rmse")) and metrics["rmse"] >= metrics["mae"] - 1e-3
        out.check("Errors consistent", consistent, "RMSE is not smaller than MAE.")
        section["baseline"] = {"name": "Always predict the average", "metric": "r2", "value": 0.0}
        better = (metrics.get("r2") or 0) > 0
        section.update(actual_vs_predicted=diagnostics.get("actual_vs_predicted") or [], test_rows=metrics.get("n_samples"))
    section["better_than_baseline"] = bool(better)
    out.check("Better than a simple baseline", better, section["baseline"]["name"] + f": {section['baseline']['metric']} {section['baseline']['value']}.", blocking=False)
    out.refs = {"model_id": str(best.id), "evaluation_id": str(evaluation.id)}
    out.section = section
    return out


# --- 9. Anomaly detection -------------------------------------------------------------------

def run_anomaly(ctx: PhaseContext) -> PhaseOutcome:
    df, db, out = ctx.cleaned_frame(), ctx.db, PhaseOutcome()
    allowed = inspect_dataset_anomaly_schema(df)["recommended_features"]
    features = [c for c in allowed if c in _numeric_columns(df)]
    if not features:
        raise SkipPhase("The dataset has no numeric columns that can be checked for unusual values.")
    contamination = float(ctx.config.get("contamination") or DEFAULT_CONTAMINATION)
    run = AnomalyDetectionRun(
        workspace_id=ctx.dataset.workspace_id, dataset_id=ctx.dataset.id, dataset_version=ctx.execution.dataset_version,
        created_by_id=ctx.user_id, algorithm=AnomalyAlgorithm.ISOLATION_FOREST, selected_features=features,
        configuration={"contamination": contamination}, status=AnomalyRunStatus.QUEUED, progress=0.0,
    )
    db.add(run)
    db.commit()
    execute_anomaly_detection(db=db, run=run, dataset=ctx.dataset, user_id=ctx.user_id)
    records = list(db.scalars(
        select(AnomalyResultRecord).where(AnomalyResultRecord.run_id == run.id).order_by(AnomalyResultRecord.anomaly_score.desc())
    ))
    severity = (run.summary or {}).get("severity_counts") or {}
    flagged = {k: int(severity.get(k, 0)) for k in ("high", "medium", "low")}
    out.check("Detection finished", run.status == AnomalyRunStatus.COMPLETED, f"Status: {run.status}.")
    out.check("All rows checked", run.total_observations == len(df), f"{run.total_observations:,} of {len(df):,} rows were scored.")
    out.check("Counts agree", sum(flagged.values()) == run.anomaly_count, f"{run.anomaly_count:,} flagged rows; severities add up to {sum(flagged.values()):,}.")
    out.check("Scores in range", all(0 <= r.anomaly_score <= 1 for r in records), "All scores lie between 0 and 1.")
    out.refs = {"anomaly_run_id": str(run.id)}
    out.section = {
        "algorithm": run.algorithm, "features": features, "contamination": contamination, "checked": run.total_observations,
        "count": run.anomaly_count, "percentage": run.anomaly_percentage, "severity": flagged,
        "score_histogram": (run.summary or {}).get("score_histogram") or [],
        "top": [
            {"row": r.record_index + 1, "score": r.anomaly_score, "severity": r.severity, "why": describe_contributions(r.feature_contributions)}
            for r in records[:10]
        ],
        "note": f"The method was set to flag about {contamination:.0%} of the rows, so the number of flagged rows follows from this "
                "setting. Row numbers refer to the cleaned data.",
    }
    return out


# --- 10. Forecasting ------------------------------------------------------------------------

def run_forecasting(ctx: PhaseContext) -> PhaseOutcome:
    settings_ = ctx.config.get("forecast")
    if not settings_:
        raise SkipPhase("No date and value column were selected for a forecast.")
    df, db, out = ctx.cleaned_frame(), ctx.db, PhaseOutcome()
    for name in (settings_["timestamp_column"], settings_["target_column"]):
        if name not in df.columns:
            raise PhaseError(f"The forecast column '{name}' is not in the cleaned data.")
    run = ForecastRun(
        workspace_id=ctx.dataset.workspace_id, dataset_id=ctx.dataset.id, dataset_version=ctx.execution.dataset_version,
        created_by_id=ctx.user_id, algorithm=settings_.get("algorithm") or ForecastAlgorithm.EXPONENTIAL_SMOOTHING,
        timestamp_column=settings_["timestamp_column"], target_column=settings_["target_column"], frequency=settings_["frequency"],
        forecast_horizon=settings_["horizon"], explanatory_columns=[], configuration={}, status=ForecastRunStatus.QUEUED, progress=0.0,
    )
    db.add(run)
    db.commit()
    execute_forecasting(db=db, run=run, dataset=ctx.dataset, user_id=ctx.user_id)
    points = list(db.scalars(
        select(ForecastResultRecord).where(ForecastResultRecord.run_id == run.id).order_by(ForecastResultRecord.timestamp)
    ))
    observed = [p for p in points if p.point_type == "historical"]
    future = [p for p in points if p.point_type != "historical"]
    metrics = run.evaluation_metrics or {}
    test, validation, baseline = (metrics.get(k) or {} for k in ("test", "validation", "baseline"))
    out.check("Forecast finished", run.status == ForecastRunStatus.COMPLETED, f"Status: {run.status}.")
    out.check("All periods forecast", len(future) == run.forecast_horizon, f"{len(future)} of {run.forecast_horizon} periods.")
    ordered = bool(observed and future) and observed[-1].timestamp < future[0].timestamp
    out.check("Forecast follows history", ordered, "All forecast dates are later than the last observed date.")
    inside = all(_finite(p.predicted_value, p.lower_bound, p.upper_bound) and p.lower_bound <= p.predicted_value <= p.upper_bound for p in future)
    out.check("Values inside their interval", inside, "Every forecast value lies inside its prediction interval.")
    out.check("Tested on unseen periods", _finite(test.get("mae"), test.get("rmse")), "Errors were measured on the latest periods, which the model had not seen.")
    if _finite(validation.get("rmse"), baseline.get("rmse")):
        out.check("Better than repeating the last value", validation["rmse"] < baseline["rmse"], f"RMSE {validation['rmse']} against {baseline['rmse']}.", blocking=False)
    keep = ("mae", "rmse", "mape", "smape")
    out.refs = {"forecast_run_id": str(run.id)}
    out.section = {
        "algorithm": run.algorithm, "timestamp_column": run.timestamp_column, "target_column": run.target_column, "frequency": run.frequency,
        "horizon": run.forecast_horizon, "test_metrics": {k: test.get(k) for k in keep},
        "validation_metrics": {k: validation.get(k) for k in keep}, "baseline_metrics": {k: baseline.get(k) for k in keep},
        "observed": [{"date": p.timestamp.isoformat(), "value": p.actual_value} for p in observed],
        "forecast": [{"date": p.timestamp.isoformat(), "value": p.predicted_value, "lower": p.lower_bound, "upper": p.upper_bound} for p in future],
        "warnings": list(dict.fromkeys((run.model_metadata or {}).get("warnings") or [])),
    }
    return out


# --- 11. AI insights ------------------------------------------------------------------------

def run_ai_insights(ctx: PhaseContext) -> PhaseOutcome:
    db, out = ctx.db, PhaseOutcome()

    def stored(model: Any, phase: str, key: str) -> Any:
        ref = ctx.refs.get(phase)
        return db.get(model, uuid.UUID(ref[key])) if ref else None

    runs = {
        "ml": stored(ModelTrainingRun, WorkflowPhase.MACHINE_LEARNING, "training_run_id"),
        "anomaly": stored(AnomalyDetectionRun, WorkflowPhase.ANOMALY_DETECTION, "anomaly_run_id"),
        "forecast": stored(ForecastRun, WorkflowPhase.FORECASTING, "forecast_run_id"),
    }
    allowed, _, _ = UsageMeteringService.check_quota(db, ctx.dataset.workspace_id, "ai_requests", 1)
    insights = asyncio.run(DatasetInsightsService.generate_dataset_insights(
        db=db, dataset=ctx.dataset, workspace_id=str(ctx.dataset.workspace_id), runs=runs, use_provider=allowed,
    ))
    providers = sorted({i["provider"] for i in insights if i["provider"] != "programmatic"})
    if providers:
        UsageMeteringService.record_usage(db, ctx.dataset.workspace_id, "ai_requests", 1)
    out.check("Findings available", bool(insights), f"{len(insights)} findings were written.")
    out.check("Backed by evidence", all(i["grounded_facts"] for i in insights), "Every finding lists the calculated facts it is based on.")
    source = (
        f"Wording by {', '.join(providers)}; AI text is used only when its numbers match the calculated results."
        if providers else
        "Written by rules from the calculated results. "
        + ("No AI service gave a usable answer." if allowed else "The monthly AI request limit is reached.")
    )
    out.check("AI service used", bool(providers), source, blocking=False)
    out.refs = {"insight_ids": [i["id"] for i in insights]}
    out.section = {
        "source": source, "providers": providers,
        "items": [
            {k: i[k] for k in ("category", "title", "summary", "details", "business_implications", "recommended_action", "evidence_strength", "provider")}
            for i in insights
        ],
    }
    return out


def json_safe(value: Any) -> Any:
    """Plain JSON types only; NaN and infinity become null because JSON cannot hold them."""
    if isinstance(value, dict):
        return {str(k): json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [json_safe(v) for v in value]
    if hasattr(value, "item") and not isinstance(value, (str, bytes)):
        value = value.item()
    if isinstance(value, float) and not np.isfinite(value):
        return None
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


PHASE_FUNCTIONS: Dict[str, Callable[[PhaseContext], PhaseOutcome]] = {
    WorkflowPhase.INGESTION: run_ingestion,
    WorkflowPhase.VALIDATION: run_validation,
    WorkflowPhase.CLEANING: run_cleaning,
    WorkflowPhase.EDA: run_eda_phase,
    WorkflowPhase.STATISTICS: run_statistics,
    WorkflowPhase.FEATURE_ENGINEERING: run_feature_engineering,
    WorkflowPhase.MACHINE_LEARNING: run_machine_learning,
    WorkflowPhase.MODEL_EVALUATION: run_model_evaluation,
    WorkflowPhase.ANOMALY_DETECTION: run_anomaly,
    WorkflowPhase.FORECASTING: run_forecasting,
    WorkflowPhase.AI_INSIGHTS: run_ai_insights,
}
