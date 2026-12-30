"""
Report phase: composes the executive summary from the validated outputs of the earlier
phases, stores it, and writes the PDF and Excel versions from the same data.
"""
import hashlib
from typing import Any, Dict, List

from sqlalchemy import delete

from app.db.base import utc_now
from app.db.models.ai import AIExecutiveSummary, AISummaryType
from app.db.models.workflow import PhaseStatus, WorkflowPhase
from app.services.storage import get_storage_service
from app.services.workflow.phases import PhaseContext, PhaseError, PhaseOutcome, json_safe

P = WorkflowPhase
EXPORT_FORMATS = ("pdf", "xlsx")



def _p(value: float) -> str:
    return "p < 0.001" if value < 0.001 else f"p = {value:.3f}"


def _significant_tests(statistics: Dict[str, Any]) -> List[Dict[str, Any]]:
    level = statistics.get("significance_level", 0.05)
    return [t for t in statistics.get("tests") or [] if t.get("p_adjusted") is not None and t["p_adjusted"] < level]


def _headline_metric(evaluation: Dict[str, Any]) -> Dict[str, Any]:
    metrics = evaluation["metrics"]
    if evaluation["task_type"] == "classification":
        return {"name": "Accuracy", "value": metrics["accuracy"], "format": "percent"}
    return {"name": "R²", "value": metrics["r2"], "format": "number"}


def _target(s: Dict[str, Any]) -> Any:
    return (s.get(P.MACHINE_LEARNING) or {}).get("target_column")


def _overview(s: Dict[str, Any]) -> List[str]:
    data, before, cleaning = s[P.INGESTION], s[P.VALIDATION], s[P.CLEANING]
    lines = [
        f"{data['name']} holds {data['rows']:,} rows and {data['columns']} columns. Its data quality score is "
        f"{before['scores']['overall']:.1f}%, with {before['missing_cells']:,} missing cells and {before['duplicate_rows']:,} duplicate rows. "
        f"After cleaning, {cleaning['rows_after']:,} rows were analysed."
    ]
    statistics = s.get(P.STATISTICS) or {}
    if statistics.get("correlations"):
        top = statistics["correlations"][0]
        lines.append(f"The strongest linear relationship is between {top['column_1']} and {top['column_2']} (r = {top['r']:.2f}, {_p(top['p_adjusted'])}).")
    significant = _significant_tests(statistics)
    if significant:
        lines.append(f"{len(significant)} of {len(statistics['tests'])} tested group comparisons show a statistically significant difference.")
    if P.MODEL_EVALUATION in s:
        e = s[P.MODEL_EVALUATION]
        headline, base = _headline_metric(e), e["baseline"]
        verdict = "better than" if e["better_than_baseline"] else "not better than"
        value = f"{headline['value']:.1%}" if headline["format"] == "percent" else f"{headline['value']:.3f}"
        base_value = f"{base['value']:.1%}" if headline["format"] == "percent" else f"{base['value']:.3f}"
        lines.append(
            f"The best model for {s[P.MACHINE_LEARNING]['target_column']} is {e['name']}, with {headline['name']} {value} on unseen test data. "
            f"This is {verdict} the simple baseline ({base_value})."
        )
    if P.ANOMALY_DETECTION in s:
        a = s[P.ANOMALY_DETECTION]
        lines.append(f"{a['count']:,} rows ({a['percentage']:.1f}%) were flagged as unusual; the detection was set to flag about {a['contamination']:.0%}.")
    if P.FORECASTING in s:
        f = s[P.FORECASTING]
        last = f["forecast"][-1]
        lines.append(
            f"{f['target_column']} is forecast at {last['value']:,.2f} for {last['date'][:10]} "
            f"(95% interval {last['lower']:,.2f} to {last['upper']:,.2f})."
        )
    return lines


def _recommendations(s: Dict[str, Any], skipped: List[Dict[str, str]]) -> Dict[str, List[str]]:
    """Each recommendation follows from one calculated result, which it names."""
    quality, analytical, business, further = [], [], [], []
    before = s[P.VALIDATION]
    worst = sorted((c for c in before["columns"] if c["missing_count"]), key=lambda c: -c["missing_count"])[:3]
    if worst:
        quality.append("Find out why values are missing in " + ", ".join(f"{c['column']} ({c['missing_pct']}%)" for c in worst) + ".")
    if before["duplicate_rows"]:
        quality.append(f"Check why the source contains {before['duplicate_rows']:,} duplicate rows. They were removed from this analysis.")
    mixed = [c["column"] for c in before["columns"] if c["inconsistent_count"]]
    if mixed:
        quality.append(f"Use one spelling per category in {', '.join(mixed[:3])}; values that differ only in case or spaces: {before['inconsistent_values']:,}.")
    broken = [c["column"] for c in before["columns"] if c["invalid_count"]]
    if broken:
        quality.append(f"Correct the {before['invalid_values']:,} values that do not fit their column in {', '.join(broken[:3])}.")

    statistics = s.get(P.STATISTICS) or {}
    target = _target(s)
    twins = [c for c in statistics.get("correlations") or [] if abs(c["r"]) >= 0.8 and target not in (c["column_1"], c["column_2"])]
    if twins:
        analytical.append(f"{twins[0]['column_1']} and {twins[0]['column_2']} carry nearly the same information (r = {twins[0]['r']:.2f}). Consider using only one of them in a model.")
    for test in _significant_tests(statistics)[:2]:
        business.append(f"{test['value_column']} differs between the groups of {test['group_column']} ({_p(test['p_adjusted'])}). Look at the groups separately before making one decision for all.")
    if P.MODEL_EVALUATION in s:
        e, ml = s[P.MODEL_EVALUATION], s[P.MACHINE_LEARNING]
        if e["better_than_baseline"]:
            analytical.append(f"Test the {e['name']} model on new data before using its predictions for decisions.")
            if ml["importance"]:
                business.append(f"{ml['importance'][0]['feature']} contributes most to predictions of {ml['target_column']}. This shows a relationship, not a cause; test it before acting on it.")
        else:
            analytical.append(f"Do not use the model for {ml['target_column']}: it is not better than a simple baseline. More rows or other columns may help.")
    if P.FORECASTING in s:
        f = s[P.FORECASTING]
        business.append(f"Plan {f['target_column']} with the range of the 95% interval, not with the single forecast value.")
        error, base = f["validation_metrics"].get("rmse"), f["baseline_metrics"].get("rmse")
        if error is not None and base is not None and error >= base:
            analytical.append("The forecast model is not better than repeating the last observed value. Try another algorithm or a longer history.")
    if P.ANOMALY_DETECTION in s and s[P.ANOMALY_DETECTION]["count"]:
        a = s[P.ANOMALY_DETECTION]
        further.append(f"Review the flagged rows, starting with row {a['top'][0]['row']}. They can be errors or genuine rare cases." if a["top"] else "Review the flagged rows.")
    if before["outlier_values"]:
        further.append(f"Check the {before['outlier_values']:,} values outside the usual range (1.5 x IQR rule) with someone who knows the data.")
    if s[P.CLEANING]["rows_after"] < 100:
        further.append(f"Collect more data: {s[P.CLEANING]['rows_after']} rows are few for reliable statistics or models.")
    for item in skipped:
        further.append(f"{item['label']} was skipped: {item['reason']}")
    return {"data_quality": quality, "analytical": analytical, "business": business, "further_investigation": further}


def _limitations(s: Dict[str, Any], skipped: List[Dict[str, str]], sampled: bool) -> List[str]:
    items = [
        "The results describe this dataset version only. They do not show cause and effect.",
        "Data quality scores measure form (complete, unique, valid, consistent), not whether the values are true.",
    ]
    if sampled:
        items.append("The file is very large, so the analyses after cleaning used a random sample of its rows.")
    unreadable = next((step for step in s[P.CLEANING]["steps"] if step["operation"] == "Unreadable values to missing"), None)
    if unreadable and unreadable["count"]:
        items.append(f"{unreadable['count']:,} entries in number and date columns could not be read and count as missing.")
    if P.STATISTICS in s:
        items.append(s[P.STATISTICS]["note"])
    if P.MODEL_EVALUATION in s:
        e = s[P.MODEL_EVALUATION]
        items.append(f"The model was tested on {e['test_rows']:,} rows held back from training. Results on other data can differ.")
        items.extend(e["warnings"])
    if P.ANOMALY_DETECTION in s:
        items.append(s[P.ANOMALY_DETECTION]["note"])
    if P.FORECASTING in s:
        items.append("The forecast assumes that past patterns continue and uses no outside information.")
        items.extend(s[P.FORECASTING]["warnings"])
    items.extend(f"{item['label']} is not part of this summary: {item['reason']}" for item in skipped)
    return list(dict.fromkeys(items))


def build_payload(ctx: PhaseContext, labels: Dict[str, str]) -> Dict[str, Any]:
    """The complete summary. Page, PDF and Excel file all show exactly this data."""
    execution, s = ctx.execution, ctx.sections
    required = (P.INGESTION, P.VALIDATION, P.CLEANING, P.EDA, P.AI_INSIGHTS)
    missing = [labels[name] for name in required if name not in s]
    if missing:
        raise PhaseError(f"Results are missing for: {', '.join(missing)}.")
    skipped = [
        {"phase": p.phase, "label": labels[p.phase], "reason": p.skip_reason or "Not applicable."}
        for p in execution.phases if p.status == PhaseStatus.SKIPPED
    ]
    data, before, cleaning = s[P.INGESTION], s[P.VALIDATION], s[P.CLEANING]
    generated = utc_now()
    evaluation = s.get(P.MODEL_EVALUATION)
    return json_safe({
        "schema_version": 1,
        "title": f"Executive Summary: {data['name']}",
        "generated_at": generated,
        "execution": {
            "id": execution.id, "dataset_id": execution.dataset_id, "dataset_version": execution.dataset_version,
            "dataset_fingerprint": execution.dataset_fingerprint, "started_at": execution.started_at, "config": execution.config,
        },
        "kpis": {
            "rows": data["rows"], "columns": data["columns"], "quality": before["scores"]["overall"], "missing_pct": before["missing_pct"],
            "model": _headline_metric(evaluation) if evaluation else None,
            "anomalies": s[P.ANOMALY_DETECTION]["count"] if P.ANOMALY_DETECTION in s else None,
        },
        "overview": _overview(s),
        "dataset": {
            **data, "missing_cells": before["missing_cells"], "duplicate_rows": before["duplicate_rows"],
            "date_ranges": s[P.EDA]["date_ranges"],
        },
        "quality": {"before": before, "after": cleaning["quality_after"]},
        "cleaning": {k: v for k, v in cleaning.items() if k != "quality_after"},
        "eda": s[P.EDA],
        "statistics": s.get(P.STATISTICS),
        "features": s.get(P.FEATURE_ENGINEERING),
        "machine_learning": s.get(P.MACHINE_LEARNING),
        "evaluation": evaluation,
        "anomalies": s.get(P.ANOMALY_DETECTION),
        "forecast": s.get(P.FORECASTING),
        "insights": s[P.AI_INSIGHTS],
        "recommendations": _recommendations(s, skipped),
        "phases": [
            {
                "phase": p.phase, "label": labels[p.phase], "status": PhaseStatus.PASSED if p.phase == P.REPORT else p.status,
                "started_at": p.started_at, "completed_at": generated if p.phase == P.REPORT else p.completed_at, "attempt": p.attempt,
                "checks_passed": sum(c["passed"] for c in p.validation_results), "checks_total": len(p.validation_results), "skip_reason": p.skip_reason,
            }
            for p in execution.phases
        ],
        "skipped": skipped,
        "methodology": [
            f"{labels[p.phase]}: {_METHODS[p.phase]}" for p in execution.phases if p.status != PhaseStatus.SKIPPED and p.phase in _METHODS
        ],
        "limitations": _limitations(s, skipped, sampled=len(ctx.cleaned_frame()) < cleaning["rows_after"]),
    })


_METHODS = {
    P.VALIDATION: "completeness, uniqueness, validity and consistency are measured on the uploaded data.",
    P.CLEANING: "text is trimmed, blank text becomes missing, empty columns and duplicate rows are removed. The uploaded file stays unchanged.",
    P.EDA: "distributions use 12 equal-width bars; correlations are Pearson coefficients.",
    P.STATISTICS: "95% confidence intervals of the mean use the t-distribution; groups are compared with the test that fits their distribution.",
    P.MACHINE_LEARNING: "several algorithms are compared by cross-validation on 80% of the rows; the best score wins.",
    P.MODEL_EVALUATION: "the selected model is measured once on the remaining 20%, which it has not seen, and compared with a simple baseline.",
    P.ANOMALY_DETECTION: "an isolation forest scores how easily a row can be separated from the others.",
    P.FORECASTING: "the model is tested on the latest periods, then fitted on the full history; intervals are 95% prediction intervals.",
    P.AI_INSIGHTS: "findings come from the calculated results; an AI service may only rephrase them, and its text is dropped if it contains other numbers.",
}


def run_report(ctx: PhaseContext) -> PhaseOutcome:
    from app.services.workflow import exports
    from app.services.workflow.runner import LABELS

    db, execution, out = ctx.db, ctx.execution, PhaseOutcome()
    payload = build_payload(ctx, LABELS)
    data, cleaning = payload["dataset"], payload["cleaning"]
    out.check("Belongs to this run", payload["execution"]["id"] == str(execution.id) and payload["execution"]["dataset_id"] == str(ctx.dataset.id), "Run, dataset and version match.")
    out.check("Row counts agree", cleaning["rows_before"] == data["rows"], f"{data['rows']:,} rows in ingestion and cleaning.")
    classification = (payload["machine_learning"] or {}).get("task_type") == "classification"
    metrics = set((payload["evaluation"] or {}).get("metrics") or {})
    mixed = bool(metrics & {"rmse", "r2"}) if classification else bool(metrics & {"accuracy", "roc_auc"})
    out.check("Metrics fit the task", not mixed, "Classification and regression metrics are not mixed.")

    files: Dict[str, Any] = {}
    storage = get_storage_service()
    charts = exports.summary_charts(payload)
    pdf, xlsx = exports.render_pdf(payload, charts), exports.render_xlsx(payload, charts)
    out.check("PDF file", pdf[:5] == b"%PDF-" and b"%%EOF" in pdf[-64:], f"{len(pdf) / 1024:,.0f} KB.")
    facts = exports.workbook_facts(xlsx)
    same = facts == {"Rows": data["rows"], "Columns": data["columns"], "Data quality score (%)": payload["kpis"]["quality"]}
    out.check("Excel file", same, "The file was read back and shows the same key figures.")
    for extension, content in (("pdf", pdf), ("xlsx", xlsx)):
        key = f"workspaces/{execution.workspace_id}/datasets/{execution.dataset_id}/workflow/{execution.id}/executive-summary.{extension}"
        size, checksum = storage.save_bytes(content, key)
        out.check(f"{extension.upper()} stored", checksum == hashlib.sha256(content).hexdigest(), "The stored file matches the generated file.")
        files[extension] = {"storage_key": key, "size_bytes": size, "checksum": checksum}

    db.execute(delete(AIExecutiveSummary).where(AIExecutiveSummary.execution_id == execution.id))
    summary = AIExecutiveSummary(
        execution_id=execution.id, payload=payload, workspace_id=execution.workspace_id, dataset_id=execution.dataset_id,
        dataset_version=execution.dataset_version, summary_type=AISummaryType.EXECUTIVE, title=payload["title"][:255],
        content="\n\n".join(payload["overview"]), key_findings=[{"finding": line} for line in payload["overview"]],
        evidence_references=[{"module": "workflow", "execution_id": str(execution.id)}], limitations="\n".join(payload["limitations"]),
        provider=(payload["insights"]["providers"] or ["programmatic"])[0], model="lumina-workflow-v1",
    )
    db.add(summary)
    db.flush()
    out.refs = {"summary_id": str(summary.id), "files": files}
    return out
