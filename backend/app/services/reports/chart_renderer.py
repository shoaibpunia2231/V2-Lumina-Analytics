"""
Phase 10: High-Resolution Chart Renderer for Enterprise PDF Reports.

Uses Matplotlib's thread-safe object-oriented Figure API (no global pyplot state)
to generate crisp PNG chart images embedded into ReportLab PDF documents.
"""
import io
from typing import Any, Dict, List, Optional

import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure


INDIGO = "#4F46E5"
TEAL = "#0EA5A4"
EMERALD = "#16A34A"
AMBER = "#D97706"
RED = "#DC2626"
SLATE_900 = "#111827"
SLATE_600 = "#475569"
SLATE_200 = "#E2E8F0"


def _figure_to_png_bytes(fig: Figure, dpi: int = 170) -> bytes:
    buf = io.BytesIO()
    FigureCanvasAgg(fig)
    fig.savefig(buf, format="png", dpi=dpi, bbox_inches="tight", facecolor="white")
    buf.seek(0)
    return buf.getvalue()


def render_completeness_chart(column_completeness: List[Dict[str, Any]]) -> Optional[bytes]:
    """Renders a horizontal bar chart showing per-column completeness percentage."""
    if not column_completeness:
        return None

    cols = column_completeness[:14]
    names = [str(c.get("column", ""))[:22] for c in cols][::-1]
    pcts = [float(c.get("completeness_pct", 100.0)) for c in cols][::-1]
    bar_colors = [
        EMERALD if p >= 95.0 else (AMBER if p >= 80.0 else RED)
        for p in pcts
    ]

    height = max(2.4, 0.32 * len(cols) + 0.9)
    fig = Figure(figsize=(7.2, height))
    ax = fig.add_subplot(111)
    bars = ax.barh(names, pcts, color=bar_colors, height=0.62, edgecolor="none")

    ax.set_xlim(0, 108)
    ax.set_xlabel("Completeness (%)", fontsize=8.5, color=SLATE_600)
    ax.set_title("Column-Level Data Completeness", fontsize=10.5, fontweight="bold", color=SLATE_900, pad=10)
    ax.tick_params(axis="both", labelsize=8, colors=SLATE_600)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(SLATE_200)
    ax.spines["bottom"].set_color(SLATE_200)
    ax.grid(axis="x", linestyle="--", alpha=0.4, color="#CBD5E1")

    for bar, pct in zip(bars, pcts):
        ax.text(
            min(pct + 1.2, 101.5),
            bar.get_y() + bar.get_height() / 2,
            f"{pct:.1f}%",
            va="center",
            ha="left",
            fontsize=7.5,
            color=SLATE_900,
            fontweight="bold",
        )

    fig.tight_layout()
    return _figure_to_png_bytes(fig)


def render_distributions_grid(histograms: List[Dict[str, Any]]) -> Optional[bytes]:
    """Renders a multi-panel grid of histograms for numeric features."""
    valid = [h for h in histograms if h.get("counts") and h.get("edges")][:6]
    if not valid:
        return None

    n = len(valid)
    ncols = 2
    nrows = (n + 1) // 2
    fig = Figure(figsize=(7.4, max(2.8, nrows * 2.35)))

    for idx, h in enumerate(valid):
        ax = fig.add_subplot(nrows, ncols, idx + 1)
        counts = np.asarray(h["counts"], dtype=float)
        edges = np.asarray(h["edges"], dtype=float)
        widths = np.diff(edges)
        centers = edges[:-1]

        ax.bar(centers, counts, width=widths * 0.9, align="edge", color=TEAL, alpha=0.85, edgecolor="white", linewidth=0.6)

        mean_val = h.get("mean")
        median_val = h.get("median")
        if mean_val is not None:
            ax.axvline(float(mean_val), color=INDIGO, linestyle="--", linewidth=1.3, label=f"Mean: {float(mean_val):.2f}")
        if median_val is not None:
            ax.axvline(float(median_val), color=AMBER, linestyle="-", linewidth=1.1, label=f"Med: {float(median_val):.2f}")

        ax.set_title(str(h.get("column", ""))[:26], fontsize=9, fontweight="bold", color=SLATE_900, pad=6)
        ax.set_ylabel("Count", fontsize=7.5, color=SLATE_600)
        ax.tick_params(axis="both", labelsize=7, colors=SLATE_600)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["left"].set_color(SLATE_200)
        ax.spines["bottom"].set_color(SLATE_200)
        ax.grid(axis="y", linestyle="--", alpha=0.35, color="#CBD5E1")
        if mean_val is not None or median_val is not None:
            ax.legend(fontsize=6.5, frameon=False, loc="upper right")

    fig.suptitle("Numeric Feature Distributions (Histograms)", fontsize=11, fontweight="bold", color=SLATE_900, y=1.01)
    fig.tight_layout()
    return _figure_to_png_bytes(fig)


def render_categorical_chart(categorical_stats: List[Dict[str, Any]]) -> Optional[bytes]:
    """Renders bar charts for up to 2 key categorical columns."""
    valid = [c for c in categorical_stats if c.get("top_values")][:2]
    if not valid:
        return None

    n = len(valid)
    fig = Figure(figsize=(7.4, 2.7))
    for idx, cat in enumerate(valid):
        ax = fig.add_subplot(1, n, idx + 1)
        items = cat["top_values"][:8]
        labels = [str(it.get("value", ""))[:16] for it in items][::-1]
        counts = [int(it.get("count", 0)) for it in items][::-1]
        ax.barh(labels, counts, color=INDIGO, alpha=0.85, height=0.6)
        ax.set_title(f"{cat.get('column', '')} Breakdown", fontsize=9.5, fontweight="bold", color=SLATE_900)
        ax.set_xlabel("Records", fontsize=8, color=SLATE_600)
        ax.tick_params(axis="both", labelsize=7.5, colors=SLATE_600)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.grid(axis="x", linestyle="--", alpha=0.35, color="#CBD5E1")

    fig.tight_layout()
    return _figure_to_png_bytes(fig)


def render_correlation_heatmap(correlation_data: Dict[str, Any]) -> Optional[bytes]:
    """Renders an annotated Pearson correlation heatmap matrix."""
    cols = correlation_data.get("columns") or []
    matrix = correlation_data.get("matrix") or []
    if len(cols) < 2 or not matrix:
        return None

    # Limit visual size to 10x10 so annotations stay crisp
    cols = cols[:10]
    arr = np.array([[np.nan if v is None else float(v) for v in row[:10]] for row in matrix[:10]], dtype=float)
    n = len(cols)

    fig_size = min(7.4, max(4.6, 0.55 * n + 1.8))
    fig = Figure(figsize=(fig_size + 0.8, fig_size * 0.78))
    ax = fig.add_subplot(111)

    im = ax.imshow(arr, cmap="coolwarm", vmin=-1.0, vmax=1.0, aspect="auto")
    cbar = fig.colorbar(im, ax=ax, fraction=0.04, pad=0.03)
    cbar.ax.tick_params(labelsize=7.5)

    short_cols = [str(c)[:14] for c in cols]
    ax.set_xticks(range(n))
    ax.set_yticks(range(n))
    ax.set_xticklabels(short_cols, rotation=38, ha="right", fontsize=7.5, color=SLATE_900)
    ax.set_yticklabels(short_cols, fontsize=7.5, color=SLATE_900)
    ax.set_title("Pearson Correlation Matrix", fontsize=10.5, fontweight="bold", color=SLATE_900, pad=10)

    for i in range(n):
        for j in range(n):
            val = arr[i, j]
            if np.isnan(val):
                ax.text(j, i, "n/a", ha="center", va="center", color=SLATE_600, fontsize=7)
                continue
            txt_color = "white" if abs(val) >= 0.55 else SLATE_900
            ax.text(j, i, f"{val:.2f}", ha="center", va="center", color=txt_color, fontsize=7, fontweight="bold" if i != j and abs(val) >= 0.5 else "normal")

    fig.tight_layout()
    return _figure_to_png_bytes(fig)


def render_ml_chart(ml_summary: Dict[str, Any]) -> Optional[bytes]:
    """Renders ML leaderboard scores and top feature importances."""
    leaderboard = ml_summary.get("leaderboard") or []
    best = ml_summary.get("best_model") or {}
    fi = best.get("feature_importances") or {}
    if not leaderboard and not fi:
        return None

    panels = (1 if leaderboard else 0) + (1 if fi else 0)
    fig = Figure(figsize=(7.4, 2.8))

    p_idx = 1
    if leaderboard:
        ax1 = fig.add_subplot(1, panels, p_idx)
        p_idx += 1
        top_models = [m for m in leaderboard if m.get("primary_metric_value") is not None][:6][::-1]
        names = [str(m.get("algorithm", "")).replace("_", " ").upper()[:18] for m in top_models]
        vals = [float(m["primary_metric_value"]) for m in top_models]
        ax1.barh(names, vals, color=INDIGO, height=0.58)
        metric_name = str(ml_summary.get("primary_metric") or "score").upper()
        ax1.set_title(f"Model Comparison ({metric_name})", fontsize=9.5, fontweight="bold", color=SLATE_900)
        ax1.tick_params(axis="both", labelsize=7.5, colors=SLATE_600)
        ax1.spines["top"].set_visible(False)
        ax1.spines["right"].set_visible(False)
        ax1.grid(axis="x", linestyle="--", alpha=0.35, color="#CBD5E1")

    if fi:
        ax2 = fig.add_subplot(1, panels, p_idx)
        sorted_fi = sorted(fi.items(), key=lambda x: x[1], reverse=True)[:8][::-1]
        f_names = [str(k)[:18] for k, _ in sorted_fi]
        f_vals = [float(v) for _, v in sorted_fi]
        ax2.barh(f_names, f_vals, color=TEAL, height=0.58)
        ax2.set_title("Top Feature Importances", fontsize=9.5, fontweight="bold", color=SLATE_900)
        ax2.tick_params(axis="both", labelsize=7.5, colors=SLATE_600)
        ax2.spines["top"].set_visible(False)
        ax2.spines["right"].set_visible(False)
        ax2.grid(axis="x", linestyle="--", alpha=0.35, color="#CBD5E1")

    fig.tight_layout()
    return _figure_to_png_bytes(fig)


def render_anomaly_chart(anomaly_summary: Dict[str, Any]) -> Optional[bytes]:
    """Renders top anomaly scores bar chart."""
    top_anoms = anomaly_summary.get("top_anomalies") or []
    if not top_anoms:
        return None

    items = top_anoms[:10][::-1]
    labels = [f"Row {r.get('row_index', 0)}" for r in items]
    scores = [float(r.get("score") or 0.0) for r in items]
    bar_colors = [
        RED if str(r.get("severity", "")).lower() in ("high", "critical") else AMBER
        for r in items
    ]

    fig = Figure(figsize=(7.2, 2.6))
    ax = fig.add_subplot(111)
    ax.barh(labels, scores, color=bar_colors, height=0.6)
    ax.set_xlabel("Anomaly Score", fontsize=8, color=SLATE_600)
    ax.set_title("Top Flagged Anomaly Scores", fontsize=10, fontweight="bold", color=SLATE_900)
    ax.tick_params(axis="both", labelsize=7.5, colors=SLATE_600)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis="x", linestyle="--", alpha=0.35, color="#CBD5E1")

    fig.tight_layout()
    return _figure_to_png_bytes(fig)


def render_forecast_chart(forecast_summary: Dict[str, Any]) -> Optional[bytes]:
    """Renders time-series forecast trajectory with 95% confidence band."""
    samples = forecast_summary.get("predictions_sample") or []
    if len(samples) < 2:
        return None

    x = np.arange(len(samples))
    labels = [str(p.get("timestamp") or idx)[:10] for idx, p in enumerate(samples)]

    def column(key: str) -> np.ndarray:
        return np.array([np.nan if p.get(key) is None else float(p[key]) for p in samples], dtype=float)

    observed = column("actual_value")
    is_future = np.array([p.get("point_type") != "historical" for p in samples])
    predicted = np.where(is_future, column("forecast_value"), np.nan)

    fig = Figure(figsize=(7.4, 2.8))
    ax = fig.add_subplot(111)
    ax.fill_between(x, np.where(is_future, column("lower_bound"), np.nan), np.where(is_future, column("upper_bound"), np.nan),
                    color=TEAL, alpha=0.18, label="95% prediction interval")
    if np.isfinite(observed).any():
        ax.plot(x, observed, color=SLATE_600, linewidth=1.8, label="Observed")
    ax.plot(x, predicted, color=INDIGO, marker="o", markersize=3.5, linewidth=2.0, linestyle="--", label="Forecast")

    step = max(1, len(labels) // 6)
    ax.set_xticks(x[::step])
    ax.set_xticklabels(labels[::step], rotation=25, ha="right", fontsize=7.5, color=SLATE_600)
    ax.set_ylabel(str(forecast_summary.get("target_column") or "Value"), fontsize=8, color=SLATE_600)
    ax.set_title("Time-Series Forecast Projection", fontsize=10, fontweight="bold", color=SLATE_900)
    ax.tick_params(axis="y", labelsize=7.5, colors=SLATE_600)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(True, linestyle="--", alpha=0.35, color="#CBD5E1")
    ax.legend(fontsize=7.5, frameon=False)

    fig.tight_layout()
    return _figure_to_png_bytes(fig)
