"""PDF and Excel versions of the executive summary. Both are drawn only from the stored payload."""
import io
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, NamedTuple, Optional, Sequence
from xml.sax.saxutils import escape

import matplotlib
import numpy as np
import openpyxl
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter, MaxNLocator
from openpyxl.drawing.image import Image as SheetImage
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.services.reports.chart_renderer import _figure_to_png_bytes, render_correlation_heatmap
from app.services.reports.excel_generator import cell_value, disable_formulas

INDIGO, TEAL, AMBER = "#4F46E5", "#0EA5A4", "#D97706"
INK, MUTED, GRID = "#111827", "#667085", "#E7EAF0"
PAGE_WIDTH = A4[0] - 100


class Chart(NamedTuple):
    section: str
    title: str
    source: str
    png: bytes


# --- Charts ---------------------------------------------------------------------------------

def _axes(title: str, height: float = 2.7, width: float = 7.0):
    fig = Figure(figsize=(width, height))
    ax = fig.add_subplot(111)
    ax.set_title(title, fontsize=10, fontweight="bold", color=INK, loc="left", pad=10)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(labelsize=7.5, colors=MUTED, length=0)
    ax.set_axisbelow(True)
    return fig, ax


def _finish(fig: Figure) -> bytes:
    fig.tight_layout()
    return _figure_to_png_bytes(fig, dpi=150)


def _short(text: Any, limit: int = 24) -> str:
    # A dollar sign would switch Matplotlib to formula mode.
    text = str(text).replace("$", r"\$")
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _bars(title: str, labels: Sequence[Any], values: Sequence[float], unit: str, fmt: str = "{:,.0f}",
          limit: Optional[float] = None, color: str = INDIGO) -> bytes:
    fig, ax = _axes(title, height=max(1.6, 0.34 * len(labels) + 0.95))
    positions = np.arange(len(labels))[::-1]
    ax.barh(positions, values, color=color, height=0.55)
    ax.set_yticks(positions, [_short(label) for label in labels])
    top = limit or (max(values) if max(values) > 0 else 1)
    low = min(0, min(values))
    ax.set_xlim(low * 1.15, top * 1.14)
    ax.set_xlabel(unit, fontsize=8, color=MUTED)
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    for y, value in zip(positions, values):
        ax.text(max(value, 0) + top * 0.012, y, fmt.format(value), va="center", fontsize=7.5, color=INK)
    return _finish(fig)


def _histogram(item: Dict[str, Any]) -> bytes:
    edges = np.asarray(item["edges"], dtype=float)
    fig, ax = _axes(f"Distribution of {_short(item['column'], 40)}", height=2.3)
    ax.bar(edges[:-1], item["counts"], width=np.diff(edges) * 0.94, align="edge", color=INDIGO)
    ax.axvline(item["median"], color=MUTED, linewidth=1.4, linestyle=(0, (5, 3)), label=f"Median {item['median']:,.2f}")
    ax.set_xlabel(_short(item["column"], 40), fontsize=8, color=MUTED)
    ax.set_ylabel("Rows", fontsize=8, color=MUTED)
    ax.yaxis.set_major_locator(MaxNLocator(integer=True, nbins=5))
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.legend(fontsize=7.5, frameon=False)
    return _finish(fig)


def _confusion(matrix: List[List[int]], classes: List[str]) -> bytes:
    values = np.asarray(matrix, dtype=float)
    size = len(classes)
    fig = Figure(figsize=(min(7.0, 3.2 + 0.45 * size), min(6.0, 2.4 + 0.35 * size)))
    ax = fig.add_subplot(111)
    ax.imshow(values, cmap="Purples", vmin=0, aspect="auto")
    ax.set_title("Confusion matrix (test rows)", fontsize=10, fontweight="bold", color=INK, loc="left", pad=10)
    ax.set_xticks(range(size), [_short(c, 14) for c in classes], fontsize=7.5, rotation=30 if size > 4 else 0)
    ax.set_yticks(range(size), [_short(c, 14) for c in classes], fontsize=7.5)
    ax.set_xlabel("Predicted class", fontsize=8, color=MUTED)
    ax.set_ylabel("Actual class", fontsize=8, color=MUTED)
    ax.tick_params(length=0)
    if size <= 12:
        for i in range(size):
            for j in range(size):
                dark = values[i, j] > values.max() * 0.55
                ax.text(j, i, f"{int(values[i, j]):,}", ha="center", va="center", fontsize=8, color="white" if dark else INK)
    return _finish(fig)


def _scatter(points: List[Dict[str, float]], target: str) -> bytes:
    actual, predicted = ([p[k] for p in points] for k in ("actual", "predicted"))
    low, high = min(actual + predicted), max(actual + predicted)
    fig, ax = _axes("Actual and predicted values (test rows)", height=3.2, width=5.2)
    ax.plot([low, high], [low, high], color=MUTED, linewidth=1.3, linestyle=(0, (5, 3)), label="Perfect prediction")
    ax.scatter(actual, predicted, s=20, color=INDIGO, edgecolors="white", linewidths=0.6, label="Test row")
    ax.set_xlabel(f"Actual {_short(target)}", fontsize=8, color=MUTED)
    ax.set_ylabel(f"Predicted {_short(target)}", fontsize=8, color=MUTED)
    ax.grid(color=GRID, linewidth=0.8)
    ax.legend(fontsize=7.5, frameon=False)
    return _finish(fig)


def _forecast(f: Dict[str, Any]) -> bytes:
    fig, ax = _axes(f"{_short(f['target_column'], 40)}: observed and forecast", height=3.0)
    when = lambda rows: [datetime.fromisoformat(r["date"]) for r in rows]  # noqa: E731
    future = when(f["forecast"])
    ax.fill_between(future, [r["lower"] for r in f["forecast"]], [r["upper"] for r in f["forecast"]], color=TEAL, alpha=0.15, linewidth=0, label="95% interval")
    ax.plot(when(f["observed"]), [r["value"] for r in f["observed"]], color=INDIGO, linewidth=2, label="Observed")
    ax.plot(future, [r["value"] for r in f["forecast"]], color=TEAL, linewidth=2, linestyle=(0, (5, 2)), label="Forecast")
    ax.set_ylabel(_short(f["target_column"]), fontsize=8, color=MUTED)
    ax.set_xlabel(_short(f["timestamp_column"]), fontsize=8, color=MUTED)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.6g}"))
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.legend(fontsize=7.5, frameon=False, ncols=3, loc="best")
    fig.autofmt_xdate(rotation=20)
    return _finish(fig)


def summary_charts(p: Dict[str, Any]) -> List[Chart]:
    charts: List[Chart] = []

    def add(section: str, title: str, source: str, png: Optional[bytes]) -> None:
        if png:
            charts.append(Chart(section, title, source, png))

    before = p["quality"]["before"]
    names = ("completeness", "uniqueness", "validity", "consistency", "overall")
    add("quality", "Data quality scores", "Data validation", _bars("Data quality scores", [n.title() for n in names], [before["scores"][n] for n in names], "Score (%)", "{:.1f}%", 100))
    missing = sorted((c for c in before["columns"] if c["missing_count"]), key=lambda c: -c["missing_count"])[:12]
    if missing:
        add("quality", "Missing values", "Data validation", _bars("Missing values by column", [c["column"] for c in missing], [c["missing_pct"] for c in missing], "Missing (%)", "{:.1f}%"))
    duplicates, rows = before["duplicate_rows"], before["row_count"]
    add("quality", "Duplicate rows", "Data validation", _bars("Unique and duplicate rows", ["Unique rows", "Duplicate rows"], [rows - duplicates, duplicates], "Rows"))
    for item in p["eda"]["histograms"][:4]:
        add("eda", f"Distribution of {item['column']}", "Exploratory analysis", _histogram(item))
    for item in p["eda"]["categories"][:2]:
        top = item["top_values"]
        add("eda", f"Most frequent values of {item['column']}", "Exploratory analysis", _bars(f"Most frequent values of {_short(item['column'], 40)}", [t["value"] for t in top], [t["count"] for t in top], "Rows"))
    if p["eda"]["correlation"]:
        add("eda", "Correlations", "Exploratory analysis", render_correlation_heatmap(p["eda"]["correlation"]))
    ml, evaluation = p["machine_learning"], p["evaluation"]
    if ml:
        scored = [m for m in ml["models"] if m["cv_score"] is not None]
        if scored:
            metric = ml["cv_metric"].replace("_", " ")
            add("ml", "Model comparison", "Machine learning", _bars(f"Model comparison ({metric}, higher is better)", [m["name"] for m in scored], [m["cv_score"] for m in scored], f"Cross-validation score ({metric})", "{:.3f}"))
        if ml["importance"]:
            top = ml["importance"][:10]
            add("ml", "Feature importance", "Machine learning", _bars("Feature importance", [i["feature"] for i in top], [i["percentage"] for i in top], "Share of total importance (%)", "{:.1f}%"))
    if evaluation and evaluation.get("confusion_matrix") and len(evaluation["classes"]) <= 20:
        add("ml", "Confusion matrix", "Model evaluation", _confusion(evaluation["confusion_matrix"], evaluation["classes"]))
    if evaluation and evaluation.get("actual_vs_predicted"):
        add("ml", "Actual and predicted values", "Model evaluation", _scatter(evaluation["actual_vs_predicted"], ml["target_column"]))
    if p["anomalies"]:
        bins = p["anomalies"]["score_histogram"]
        if bins:
            fig, ax = _axes("Distribution of anomaly scores", height=2.4)
            starts = [b["bin_start"] for b in bins]
            ax.bar(starts, [b["count"] for b in bins], width=[(b["bin_end"] - b["bin_start"]) * 0.94 for b in bins], align="edge", color=INDIGO)
            ax.set_xlabel("Anomaly score (0 = usual, 1 = very unusual)", fontsize=8, color=MUTED)
            ax.set_ylabel("Rows", fontsize=8, color=MUTED)
            ax.grid(axis="y", color=GRID, linewidth=0.8)
            add("anomalies", "Distribution of anomaly scores", "Anomaly detection", _finish(fig))
    if p["forecast"]:
        add("forecast", "Observed and forecast values", "Forecasting", _forecast(p["forecast"]))
    return charts


# --- Shared tables --------------------------------------------------------------------------

def _n(value: Any, digits: int = 2) -> str:
    if value is None:
        return "n/a"
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, int):
        return f"{value:,}"
    if value != 0 and abs(value) < 10 ** -digits:
        return f"{value:.2e}"
    return f"{value:,.{digits}f}"


METRIC_LABELS = {
    "accuracy": "Accuracy", "precision_macro": "Precision (average of classes)", "recall_macro": "Recall (average of classes)",
    "f1_macro": "F1 (average of classes)", "roc_auc": "ROC-AUC", "mae": "Mean absolute error", "mse": "Mean squared error",
    "rmse": "Root mean squared error", "r2": "R²", "mape": "Mean absolute percentage error (share)", "smape": "Symmetric MAPE (%)",
}


def _time(value: Optional[str]) -> str:
    return datetime.fromisoformat(value).astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M") if value else "-"


def _checks(phase: Dict[str, Any]) -> str:
    """A passed phase has no failed blocking checks, so the rest are remarks about the data."""
    remarks = phase["checks_total"] - phase["checks_passed"]
    if not phase["checks_total"]:
        return "-"
    return f"{phase['checks_passed']} passed" + (f", {remarks} to note" if remarks else "")


def _cell(value: Any, header: str) -> str:
    if header.startswith("p") and isinstance(value, float):
        return "< 0.001" if value < 0.001 else f"{value:.3f}"
    return _n(value, 4) if header != "Missing (%)" else _n(value, 2)


def _tables(p: Dict[str, Any]) -> Dict[str, List[tuple]]:
    """Raw-value tables per section: (title, header, rows). PDF and Excel both use them."""
    d, before, after = p["dataset"], p["quality"]["before"], p["quality"]["after"]
    t: Dict[str, List[tuple]] = {k: [] for k in ("dataset", "quality", "eda", "statistics", "ml", "anomalies", "forecast", "execution")}
    ranges = [(f"Date range of {r['column']}", f"{r['start'][:10]} to {r['end'][:10]}") for r in d["date_ranges"]]
    t["dataset"].append(("Dataset", ["Property", "Value"], [
        ("Name", d["name"]), ("Version", p["execution"]["dataset_version"]), ("Rows", d["rows"]), ("Columns", d["columns"]),
        *((f"{kind.title()} columns", count) for kind, count in d["column_kinds"].items()),
        ("Missing cells", d["missing_cells"]), ("Duplicate rows", d["duplicate_rows"]),
        ("File size (KB)", round((d["file_size_bytes"] or 0) / 1024, 1)), *ranges,
    ]))
    t["quality"].append(("Quality scores", ["Measure", "Uploaded (%)", "Cleaned (%)", "Formula"], [
        (name.title(), before["scores"][name], after["scores"][name], before["formulas"][name])
        for name in ("completeness", "uniqueness", "validity", "consistency", "overall")
    ]))
    t["quality"].append(("Cleaning steps", ["Step", "Changed", "Unit", "Explanation"], [(s["operation"], s["count"], s["unit"], s["detail"]) for s in p["cleaning"]["steps"]]))
    t["quality"].append(("Quality by column", ["Column", "Missing", "Missing (%)", "Invalid", "Inconsistent", "Outliers"], [
        (c["column"], c["missing_count"], c["missing_pct"], c["invalid_count"], c["inconsistent_count"], c["outlier_count"]) for c in before["columns"][:40]
    ]))
    if p["statistics"]:
        s = p["statistics"]
        t["statistics"].append(("Descriptive statistics", ["Column", "Count", "Mean", "Median", "Std. dev.", "Min", "25%", "75%", "Max"], [
            (r["column"], r["count"], r["mean"], r["median"], r["std"], r["min"], r["p25"], r["p75"], r["max"]) for r in s["descriptive"]
        ]))
        t["statistics"].append(("Mean with 95% confidence interval", ["Column", "Mean", "Lower", "Upper", "Count"], [(r["column"], r["mean"], r["lower"], r["upper"], r["count"]) for r in s["intervals"]]))
        if s["correlations"]:
            t["statistics"].append(("Correlations", ["Column 1", "Column 2", "r", "95% lower", "95% upper", "p (adjusted)"], [
                (r["column_1"], r["column_2"], r["r"], r["lower"], r["upper"], r["p_adjusted"]) for r in s["correlations"]
            ]))
        if s["tests"]:
            t["statistics"].append(("Group comparisons", ["Value", "Groups", "Test", "Statistic", "p", "p (adjusted)", "Effect size"], [
                (r["value_column"], r["group_column"], r["test"], r["statistic"], r["p_value"], r["p_adjusted"], r["effect_size"]) for r in s["tests"]
            ]))
    if p["machine_learning"]:
        ml = p["machine_learning"]
        t["ml"].append(("Models", ["Model", f"Cross-validation ({(ml['cv_metric'] or '').replace('_', ' ')})", "Std. dev.", "Seconds", "Selected"], [
            (m["name"], m["cv_score"], m["cv_std"], m["seconds"], "Yes" if m["selected"] else "") for m in ml["models"]
        ]))
    if p["evaluation"]:
        e = p["evaluation"]
        rows = [(METRIC_LABELS[k], v) for k, v in e["metrics"].items() if v is not None]
        rows.append((f"Baseline {METRIC_LABELS[e['baseline']['metric']]} ({e['baseline']['name'].lower()})", e["baseline"]["value"]))
        t["ml"].append((f"Test results of {e['name']}", ["Measure", "Value"], rows))
    if p["anomalies"]:
        a = p["anomalies"]
        t["anomalies"].append(("Result", ["Measure", "Value"], [
            ("Method", a["algorithm"].replace("_", " ")), ("Rows checked", a["checked"]), ("Rows flagged", a["count"]), ("Flagged (%)", a["percentage"]),
            *((f"{k.title()} severity", v) for k, v in a["severity"].items()),
        ]))
        t["anomalies"].append(("Most unusual rows", ["Row in cleaned data", "Score", "Severity", "Main contributors"], [(r["row"], r["score"], r["severity"], r["why"]) for r in a["top"]]))
    if p["forecast"]:
        f = p["forecast"]
        t["forecast"].append(("Forecast errors", ["Measure", "Test periods", "Validation periods", "Last-value baseline (validation)"], [
            ("Mean absolute percentage error (%)" if k == "mape" else METRIC_LABELS[k], f["test_metrics"][k], f["validation_metrics"][k], f["baseline_metrics"][k]) for k in f["test_metrics"]
        ]))
        t["forecast"].append(("Forecast values", ["Date", "Forecast", "95% lower", "95% upper"], [(r["date"][:16].replace("T", " "), r["value"], r["lower"], r["upper"]) for r in f["forecast"]]))
    t["execution"].append(("Phases", ["Phase", "Status", "Started (UTC)", "Finished (UTC)", "Attempts", "Checks"], [
        (r["label"], r["status"].title(), _time(r["started_at"]), _time(r["completed_at"]), r["attempt"], _checks(r))
        for r in p["phases"]
    ]))
    t["execution"].append(("Run", ["Property", "Value"], [
        ("Run ID", p["execution"]["id"]), ("Dataset ID", p["execution"]["dataset_id"]), ("Data fingerprint (SHA-256)", p["execution"]["dataset_fingerprint"]),
        ("Summary created (UTC)", _time(p["generated_at"])),
    ]))
    return t


RECOMMENDATION_LABELS = {"data_quality": "Data quality", "analytical": "Analysis", "business": "Business", "further_investigation": "Further investigation"}
SECTIONS = (
    ("dataset", "Dataset Overview"), ("quality", "Data Quality"), ("eda", "Exploratory Data Analysis"), ("statistics", "Statistical Analysis"),
    ("anomalies", "Anomaly Detection"), ("ml", "Machine Learning"), ("forecast", "Forecasting"),
)
_SKIP_KEYS = {"statistics": ("statistics",), "ml": ("machine_learning",), "anomalies": ("anomaly_detection",), "forecast": ("forecasting",)}


def _skip_reason(p: Dict[str, Any], section: str) -> Optional[str]:
    return next((s["reason"] for s in p["skipped"] if s["phase"] in _SKIP_KEYS.get(section, ())), None)


# --- PDF ------------------------------------------------------------------------------------

def _fonts() -> None:
    """DejaVu Sans ships with Matplotlib and covers far more letters than the PDF base fonts."""
    if "DejaVuSans" not in pdfmetrics.getRegisteredFontNames():
        folder = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
        pdfmetrics.registerFont(TTFont("DejaVuSans", str(folder / "DejaVuSans.ttf")))
        pdfmetrics.registerFont(TTFont("DejaVuSans-Bold", str(folder / "DejaVuSans-Bold.ttf")))


def _style(name: str, size: float, color: str = INK, bold: bool = False, **extra: Any) -> ParagraphStyle:
    extra.setdefault("leading", size * 1.45)
    return ParagraphStyle(name, fontName="DejaVuSans-Bold" if bold else "DejaVuSans", fontSize=size, textColor=colors.HexColor(color), **extra)


def render_pdf(p: Dict[str, Any], charts: List[Chart]) -> bytes:
    _fonts()
    title = _style("title", 19, bold=True, spaceAfter=4)
    heading = _style("heading", 13, bold=True, spaceBefore=14, spaceAfter=6, keepWithNext=1)
    sub = _style("sub", 9.5, bold=True, spaceBefore=8, spaceAfter=4, keepWithNext=1)
    body, small = _style("body", 8.8, spaceAfter=5), _style("small", 7.4, MUTED, spaceAfter=4)
    cell, head = _style("cell", 7), _style("head", 7, "#FFFFFF", bold=True)
    bullet = _style("bullet", 8.8, leftIndent=12, bulletIndent=2, spaceAfter=3)
    story: List[Any] = []

    def text(value: Any, style: ParagraphStyle) -> Paragraph:
        return Paragraph(escape(str(value)), style)

    def bullets(items: Sequence[str]) -> None:
        story.extend(Paragraph(escape(item), bullet, bulletText="•") for item in items)

    def table(name: str, header: List[str], rows: List[tuple], limit: int = 40) -> None:
        shown = rows[:limit]
        grid = [[text(h, head) for h in header]] + [[text(_cell(v, h), cell) for v, h in zip(row, header)] for row in shown]
        # Width follows the longest text of each column, within limits.
        weight = [min(46, max(9, *(len(_n(row[i], 4)) for row in [header, *shown]))) for i in range(len(header))]
        flowable = Table(grid, colWidths=[PAGE_WIDTH * w / sum(weight) for w in weight], repeatRows=1)
        flowable.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#111827")), ("LINEBELOW", (0, 1), (-1, -1), 0.4, colors.HexColor(GRID)),
            ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ]))
        story.extend([text(name, sub), flowable])
        if len(rows) > limit:
            story.append(text(f"The first {limit} of {len(rows)} rows. The Excel file has all rows.", small))

    d, k = p["dataset"], p["kpis"]
    story += [text("LUMINA ANALYTICS", _style("brand", 8, INDIGO, bold=True, spaceAfter=6)), text(p["title"], title)]
    story.append(text(f"Workflow completed. Created {_time(p['generated_at'])} UTC from dataset version {p['execution']['dataset_version']}.", small))
    model = k["model"]
    tiles = [
        (f"{k['rows']:,}", "Rows"), (f"{k['columns']:,}", "Columns"), (f"{k['quality']:.1f}%", "Data quality"), (f"{k['missing_pct']:.1f}%", "Missing cells"),
        ((f"{model['value']:.1%}" if model["format"] == "percent" else f"{model['value']:.3f}") if model else "Skipped", f"Model {model['name']}" if model else "Model"),
        (f"{k['anomalies']:,}" if k["anomalies"] is not None else "Skipped", "Flagged rows"),
    ]
    kpi = Table([[text(v, _style("kpi", 12, bold=True)) for v, _ in tiles], [text(label, small) for _, label in tiles]], colWidths=[PAGE_WIDTH / 6] * 6)
    kpi.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor(GRID)), ("INNERGRID", (0, 0), (-1, 0), 0, colors.white), ("LEFTPADDING", (0, 0), (-1, -1), 8), ("TOPPADDING", (0, 0), (-1, 0), 8)]))
    story += [Spacer(1, 4), kpi, text("1. Executive Overview", heading)]
    story += [text(line, body) for line in p["overview"]]

    tables = _tables(p)
    number = 2
    for key, label in SECTIONS:
        section_heading = text(f"{number}. {label}", heading)
        number += 1
        section_charts = [c for c in charts if c.section == key]
        if section_charts:
            # The heading moves to the next page together with the first chart.
            intro_start = len(story)
        story.append(section_heading)
        reason = _skip_reason(p, key)
        if reason:
            story.append(text(f"Skipped: {reason}", body))
            continue
        if key == "ml" and p["machine_learning"]:
            ml, features = p["machine_learning"], p["features"]
            story.append(text(f"Task: {ml['task_type']}. Target: {ml['target_column']}. Inputs: {', '.join(ml['features'])}.", body))
            story.append(text(f"{p['evaluation']['split']}. {' '.join(features['steps'])}", small))
        if key == "forecast":
            f = p["forecast"]
            story.append(text(f"{f['target_column']} by {f['timestamp_column']}, method: {f['algorithm'].replace('_', ' ')}, {f['horizon']} periods ahead.", body))
        for position, chart in enumerate(section_charts):
            image = Image(io.BytesIO(chart.png))
            scale = min(PAGE_WIDTH * 0.92 / image.imageWidth, 235 / image.imageHeight)
            image.drawWidth, image.drawHeight, image.hAlign = image.imageWidth * scale, image.imageHeight * scale, "LEFT"
            block = [image, text(f"Source: {chart.source} phase", small)]
            if position == 0:
                block = story[intro_start:] + block
                del story[intro_start:]
            story.append(KeepTogether(block))
        for item in tables[key]:
            table(*item)
        note = (p[{"statistics": "statistics", "anomalies": "anomalies", "quality": "cleaning"}[key]] or {}).get("note") if key in ("statistics", "anomalies", "quality") else None
        if note:
            story += [Spacer(1, 4), text(note, small)]

    story += [text(f"{number}. AI Insights", heading), text(p["insights"]["source"], small)]
    for item in p["insights"]["items"]:
        story += [text(item["title"], sub), text(item["details"] or item["summary"], body)]
    story.append(text(f"{number + 1}. Recommendations", heading))
    if not any(p["recommendations"].values()):
        story.append(text("No recommendation follows from the results.", body))
    for key, label in RECOMMENDATION_LABELS.items():
        if p["recommendations"][key]:
            story.append(text(label, sub))
            bullets(p["recommendations"][key])
    story.append(text(f"{number + 2}. Methodology and Run Information", heading))
    bullets(p["methodology"])
    for item in tables["execution"]:
        table(*item)
    story.append(text(f"{number + 3}. Limitations", heading))
    bullets(p["limitations"])

    def footer(canvas: Any, doc: Any) -> None:
        canvas.setFont("DejaVuSans", 7)
        canvas.setFillColor(colors.HexColor(MUTED))
        canvas.drawString(50, 26, p["title"][:90])
        canvas.drawRightString(A4[0] - 50, 26, f"Page {doc.page}")

    buffer = io.BytesIO()
    SimpleDocTemplate(buffer, pagesize=A4, leftMargin=50, rightMargin=50, topMargin=46, bottomMargin=46, title=p["title"], author="Lumina Analytics").build(
        story, onFirstPage=footer, onLaterPages=footer
    )
    return buffer.getvalue()


# --- Excel ----------------------------------------------------------------------------------

def render_xlsx(p: Dict[str, Any], charts: List[Chart]) -> bytes:
    book = openpyxl.Workbook()
    fill, white = PatternFill("solid", start_color="111827"), Font(bold=True, color="FFFFFF")

    def sheet(name: str):
        created = book.create_sheet(name)
        created.sheet_view.showGridLines = False
        return created

    def heading(ws: Any, row: int, value: str, size: int = 12) -> int:
        ws.cell(row, 1, cell_value(value)).font = Font(bold=True, size=size)
        return row + 1

    def table(ws: Any, row: int, name: str, header: List[str], rows: List[tuple]) -> int:
        row = heading(ws, row, name)
        for r, values in enumerate([header, *rows], row):
            for c, value in enumerate(values, 1):
                target = ws.cell(r, c, cell_value(value))
                target.alignment = Alignment(vertical="top", wrap_text=isinstance(value, str) and len(value) > 40)
                if r == row:
                    target.font, target.fill = white, fill
                elif isinstance(value, int) and not isinstance(value, bool):
                    target.number_format = "#,##0"
        return row + len(rows) + 2

    def lines(ws: Any, row: int, values: Sequence[str]) -> int:
        for value in values:
            ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=6)
            ws.cell(row, 1, cell_value(value)).alignment = Alignment(wrap_text=True, vertical="top")
            ws.row_dimensions[row].height = 15 * math.ceil(len(value) / 125)
            row += 1
        return row + 1

    ws = book.active
    ws.title = "Summary"
    ws.sheet_view.showGridLines = False
    row = heading(ws, 1, p["title"], 16)
    row = lines(ws, row, [f"Created {_time(p['generated_at'])} UTC from dataset version {p['execution']['dataset_version']}."])
    k = p["kpis"]
    row = table(ws, row, "Key figures", ["Figure", "Value"], [
        ("Rows", k["rows"]), ("Columns", k["columns"]), ("Data quality score (%)", k["quality"]), ("Missing cells (%)", k["missing_pct"]),
        (f"Model {k['model']['name']}" if k["model"] else "Model", k["model"]["value"] if k["model"] else "Skipped"),
        ("Flagged rows", k["anomalies"] if k["anomalies"] is not None else "Skipped"),
    ])
    row = lines(ws, heading(ws, row, "Overview"), p["overview"])
    for key, label in RECOMMENDATION_LABELS.items():
        if p["recommendations"][key]:
            row = lines(ws, heading(ws, row, f"Recommendations: {label}"), p["recommendations"][key])
    lines(ws, heading(ws, row, "Limitations"), p["limitations"])

    tables = _tables(p)
    for key, label in SECTIONS:
        reason = _skip_reason(p, key)
        if not tables[key] and not reason:
            continue
        ws, row = sheet(label[:31]), 1
        if reason:
            lines(ws, row, [f"Skipped: {reason}"])
        for item in tables[key]:
            row = table(ws, row, *item)
    if p["forecast"]:
        table(book["Forecasting"], row_after(book["Forecasting"]), "Observed values", ["Date", "Observed"], [(r["date"][:16].replace("T", " "), r["value"]) for r in p["forecast"]["observed"]])
    items = p["insights"]["items"]
    ws = sheet("AI Insights")
    row = lines(ws, 1, [p["insights"]["source"]])
    table(ws, row, "Findings", ["Title", "Finding", "Recommended action", "Evidence"], [(i["title"], i["details"] or i["summary"], i["recommended_action"], i["evidence_strength"]) for i in items])
    ws, row = sheet("Methodology"), 1
    row = lines(ws, heading(ws, row, "Methodology"), p["methodology"])
    for item in tables["execution"]:
        row = table(ws, row, *item)

    ws, row = sheet("Charts"), 1
    for chart in charts:
        heading(ws, row, f"{chart.title} (source: {chart.source} phase)", 11)
        image = SheetImage(io.BytesIO(chart.png))
        ratio = 620 / image.width
        image.width, image.height = 620, image.height * ratio
        ws.add_image(image, f"A{row + 1}")
        row += int(image.height / 20) + 4

    for ws in book.worksheets:
        if ws.title == "Charts":
            continue
        for index in range(1, ws.max_column + 1):
            merged = {r.min_row for r in ws.merged_cells.ranges}
            lengths = [len(str(c.value)) for c in ws[get_column_letter(index)] if c.value is not None and c.row not in merged]
            ws.column_dimensions[get_column_letter(index)].width = min(60, max([12, *(n + 2 for n in lengths)]))
    disable_formulas(book)
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()


def row_after(ws: Any) -> int:
    return ws.max_row + 2


def workbook_facts(content: bytes) -> Dict[str, Any]:
    """Read key figures back from a generated workbook to confirm what was written."""
    ws = openpyxl.load_workbook(io.BytesIO(content), read_only=True)["Summary"]
    wanted = ("Rows", "Columns", "Data quality score (%)")
    return {row[0]: row[1] for row in ws.iter_rows(max_col=2, values_only=True) if row[0] in wanted}
