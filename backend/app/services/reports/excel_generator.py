"""
Phase 10: Professional Enterprise Excel (XLSX) Export Generator.

Constructs multi-worksheet analytical workbooks with frozen headers,
styled typography, alternating row shading, and auto-filters using openpyxl.
"""
import io
import math
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import openpyxl
import pandas as pd
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from app.services.reports.data_collector import ReportDataBundle


def cell_value(value: Any) -> Any:
    """Convert a data value to something Excel can store; missing values become empty cells."""
    if isinstance(value, (list, dict, tuple, set)):
        return str(value)
    if value is None or pd.isna(value):
        return None
    if hasattr(value, "item"):
        value = value.item()
    if isinstance(value, pd.Timestamp):
        value = value.to_pydatetime()
    if isinstance(value, datetime):
        return value.replace(tzinfo=None)
    if isinstance(value, float) and not math.isfinite(value):
        return str(value)
    if isinstance(value, (bool, int, float)):
        return value
    return ILLEGAL_CHARACTERS_RE.sub("", str(value))[:32767]


def rounded(value: Any, digits: int = 4) -> Any:
    return "n/a" if value is None else round(float(value), digits)


def disable_formulas(workbook: openpyxl.Workbook) -> None:
    """Reports contain no formulas, so text starting with "=" is data and must stay text."""
    for sheet in workbook.worksheets:
        for row in sheet.iter_rows():
            for cell in row:
                if cell.data_type == "f":
                    cell.data_type = "s"


class ExcelReportGenerator:
    """
    Renders analytical datasets and models into structured, multi-tab Excel workbooks.
    """
    def __init__(self, title: str, report_type: str, data: ReportDataBundle):
        self.title = title
        self.report_type = report_type
        self.data = data
        self.wb = openpyxl.Workbook()
        # Remove default active sheet later or rename it
        self.header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
        self.header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
        self.title_font = Font(name="Calibri", size=14, bold=True, color="0F172A")
        self.sub_font = Font(name="Calibri", size=10, italic=True, color="64748B")
        self.bold_font = Font(name="Calibri", size=11, bold=True, color="0F172A")
        self.regular_font = Font(name="Calibri", size=10, color="1E293B")
        self.border_thin = Border(
            left=Side(style="thin", color="E2E8F0"),
            right=Side(style="thin", color="E2E8F0"),
            top=Side(style="thin", color="E2E8F0"),
            bottom=Side(style="thin", color="E2E8F0"),
        )
        self.zebra_fill = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")

    def generate(self) -> bytes:
        """Constructs all tabs and returns the binary XLSX bytes."""
        # 1. Overview Tab
        ws_overview = self.wb.active
        ws_overview.title = "Overview & Lineage"
        self._build_overview_tab(ws_overview)

        # 2. Quality Tab
        if self.data.wants("data_quality") and (self.data.quality or self.data.profiling):
            ws_quality = self.wb.create_sheet(title="Data Quality")
            self._build_quality_tab(ws_quality)

        # 3. Anomaly Tab
        if self.data.wants("anomaly_detection") and self.data.anomaly_summary:
            ws_anom = self.wb.create_sheet(title="Anomaly Detection")
            self._build_anomaly_tab(ws_anom)

        # 4. Machine Learning Tab
        if self.data.wants("machine_learning") and self.data.ml_summary:
            ws_ml = self.wb.create_sheet(title="Machine Learning")
            self._build_ml_tab(ws_ml)

        # 5. Forecasting Tab
        if self.data.wants("forecasting") and self.data.forecast_summary:
            ws_fc = self.wb.create_sheet(title="Forecasting Results")
            self._build_forecast_tab(ws_fc)

        # 6. AI Insights Tab
        if self.data.wants("ai_insights") and self.data.ai_insights:
            ws_ins = self.wb.create_sheet(title="AI Insights")
            self._build_insights_tab(ws_ins)

        # 7. Data Preview Tab
        if self.data.wants("dataset_overview") and self.data.data_preview:
            ws_prev = self.wb.create_sheet(title="Data Preview")
            self._build_preview_tab(ws_prev)

        disable_formulas(self.wb)
        buffer = io.BytesIO()
        self.wb.save(buffer)
        buffer.seek(0)
        return buffer.getvalue()

    def _auto_fit_columns(self, ws, max_len_cap: int = 50):
        for col in ws.columns:
            max_len = 0
            col_letter = get_column_letter(col[0].column)
            for cell in col:
                val_str = str(cell.value or "")
                if len(val_str) > max_len:
                    max_len = len(val_str)
            ws.column_dimensions[col_letter].width = min(max_len_cap, max(max_len + 3, 12))

    def _build_overview_tab(self, ws):
        ws.views.sheetView[0].showGridLines = True
        ws["A1"] = "Lumina Analytics — Report Overview"
        ws["A1"].font = self.title_font
        ws["A2"] = f"Report: {self.title}  |  Type: {self.report_type}  |  Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}"
        ws["A2"].font = self.sub_font

        headers = ["Metadata Dimension", "Value"]
        for col_idx, h in enumerate(headers, 1):
            cell = ws.cell(row=4, column=col_idx, value=h)
            cell.font = self.header_font
            cell.fill = self.header_fill
            cell.alignment = Alignment(horizontal="left", vertical="center")

        ds = self.data.dataset_info or {}
        lin = self.data.lineage or {}
        rows = [
            ("Dataset Name", ds.get("name", "N/A")),
            ("Active Version", ds.get("version", 1)),
            ("Storage Format", str(ds.get("file_format", "parquet")).upper()),
            ("Total Records", ds.get("row_count", 0)),
            ("Total Columns", ds.get("column_count", 0)),
            ("Workspace ID", lin.get("workspace_id", "N/A")),
            ("Dataset ID", lin.get("dataset_id", "N/A")),
            ("Analysis Runs", ", ".join(lin.get("analysis_run_ids", [])) or "None"),
            ("ML Models", ", ".join(lin.get("ml_model_ids", [])) or "None"),
            ("Anomaly Run ID", ", ".join(lin.get("anomaly_run_ids", [])) or "None"),
            ("Forecast Run ID", ", ".join(lin.get("forecast_run_ids", [])) or "None"),
            ("AI Summary ID", lin.get("ai_summary_id") or "None"),
        ]

        for row_idx, (dim, val) in enumerate(rows, 5):
            c1 = ws.cell(row=row_idx, column=1, value=dim)
            c2 = ws.cell(row=row_idx, column=2, value=str(val))
            c1.font = self.bold_font
            c2.font = self.regular_font
            c1.border = self.border_thin
            c2.border = self.border_thin
            if row_idx % 2 == 0:
                c1.fill = self.zebra_fill
                c2.fill = self.zebra_fill

        ws.freeze_panes = "A5"
        self._auto_fit_columns(ws)

    def _build_quality_tab(self, ws):
        ws.views.sheetView[0].showGridLines = True
        ws["A1"] = "Data Quality & Profiling Assessment"
        ws["A1"].font = self.title_font

        headers = ["Metric", "Measurement", "Unit"]
        for col_idx, h in enumerate(headers, 1):
            cell = ws.cell(row=3, column=col_idx, value=h)
            cell.font = self.header_font
            cell.fill = self.header_fill

        q = self.data.quality or {}
        rows = [
            ("Completeness Score", q.get("completeness_score", "not measured"), "%"),
            ("Uniqueness Score", q.get("uniqueness_score", "not measured"), "%"),
            ("Validity Score", q.get("validity_score", "not measured"), "%"),
            ("Consistency Score", q.get("consistency_score", "not measured"), "%"),
            ("Duplicate Records", q.get("duplicate_count", 0), "rows"),
            ("Missing Value Cells", q.get("missing_cells_count", 0), "cells"),
        ]
        for row_idx, (m, v, u) in enumerate(rows, 4):
            c1 = ws.cell(row=row_idx, column=1, value=m)
            c2 = ws.cell(row=row_idx, column=2, value=v)
            c3 = ws.cell(row=row_idx, column=3, value=u)
            for c in (c1, c2, c3):
                c.font = self.regular_font
                c.border = self.border_thin
            if row_idx % 2 == 0:
                c1.fill = self.zebra_fill
                c2.fill = self.zebra_fill
                c3.fill = self.zebra_fill

        ws.freeze_panes = "A4"
        self._auto_fit_columns(ws)

    def _build_ml_tab(self, ws):
        ws.views.sheetView[0].showGridLines = True
        ws["A1"] = "Automated Machine Learning Model Leaderboard"
        ws["A1"].font = self.title_font

        ml = self.data.ml_summary or {}
        ws["A2"] = f"Task: {ml.get('task_type', 'N/A').title()} | Target: {ml.get('target_column', 'N/A')} | Primary Metric: {ml.get('primary_metric', 'N/A')}"
        ws["A2"].font = self.sub_font

        headers = ["Rank", "Algorithm", "Primary Metric Score", "Training Time (s)"]
        for col_idx, h in enumerate(headers, 1):
            cell = ws.cell(row=4, column=col_idx, value=h)
            cell.font = self.header_font
            cell.fill = self.header_fill

        for idx, m in enumerate(ml.get("leaderboard", []), 1):
            row_idx = 4 + idx
            c1 = ws.cell(row=row_idx, column=1, value=idx)
            c2 = ws.cell(row=row_idx, column=2, value=str(m.get("algorithm", "")).upper())
            c3 = ws.cell(row=row_idx, column=3, value=rounded(m.get("primary_metric_value")))
            c4 = ws.cell(row=row_idx, column=4, value=rounded(m.get("training_time_seconds"), 2))
            for c in (c1, c2, c3, c4):
                c.font = self.regular_font
                c.border = self.border_thin
            if row_idx % 2 == 0:
                for c in (c1, c2, c3, c4):
                    c.fill = self.zebra_fill

        ws.auto_filter.ref = f"A4:D{4 + len(ml.get('leaderboard', []))}"
        ws.freeze_panes = "A5"
        self._auto_fit_columns(ws)

    def _build_anomaly_tab(self, ws):
        ws.views.sheetView[0].showGridLines = True
        ws["A1"] = "Anomaly Detection Outliers"
        ws["A1"].font = self.title_font

        an = self.data.anomaly_summary or {}
        ws["A2"] = f"Algorithm: {an.get('algorithm', 'N/A').upper()} | Outlier Count: {an.get('anomaly_count', 0)} ({an.get('anomaly_percentage', 0):.2f}%)"
        ws["A2"].font = self.sub_font

        headers = ["Row Index", "Anomaly Score", "Severity", "Flagged Reasons"]
        for col_idx, h in enumerate(headers, 1):
            cell = ws.cell(row=4, column=col_idx, value=h)
            cell.font = self.header_font
            cell.fill = self.header_fill

        for idx, r in enumerate(an.get("top_anomalies", []), 1):
            row_idx = 4 + idx
            c1 = ws.cell(row=row_idx, column=1, value=r.get("row_index", 0))
            c2 = ws.cell(row=row_idx, column=2, value=rounded(r.get("score")))
            c3 = ws.cell(row=row_idx, column=3, value=str(r.get("severity", "medium")).upper())
            c4 = ws.cell(row=row_idx, column=4, value=str(r.get("details", "")))
            for c in (c1, c2, c3, c4):
                c.font = self.regular_font
                c.border = self.border_thin
            if row_idx % 2 == 0:
                for c in (c1, c2, c3, c4):
                    c.fill = self.zebra_fill

        ws.freeze_panes = "A5"
        self._auto_fit_columns(ws)

    def _build_forecast_tab(self, ws):
        ws.views.sheetView[0].showGridLines = True
        ws["A1"] = "Time-Series Forecasting Projections"
        ws["A1"].font = self.title_font

        fc = self.data.forecast_summary or {}
        ws["A2"] = f"Algorithm: {fc.get('algorithm', 'N/A').upper()} | Target: {fc.get('target_column', 'N/A')} | Horizon: {fc.get('forecast_horizon', 0)}"
        ws["A2"].font = self.sub_font

        headers = ["Timestamp", "Point Type", "Observed Value", "Forecast Value", "Lower 95% Bound", "Upper 95% Bound"]
        for col_idx, h in enumerate(headers, 1):
            cell = ws.cell(row=4, column=col_idx, value=h)
            cell.font = self.header_font
            cell.fill = self.header_fill

        for idx, p in enumerate(fc.get("predictions_sample", []), 1):
            row_idx = 4 + idx
            c1 = ws.cell(row=row_idx, column=1, value=str(p.get("timestamp", "N/A")))
            c2 = ws.cell(row=row_idx, column=2, value=str(p.get("point_type", "forecast")).upper())
            values = [p.get("actual_value"), p.get("forecast_value"), p.get("lower_bound"), p.get("upper_bound")]
            cells = [c1, c2] + [
                ws.cell(row=row_idx, column=col, value="" if v is None else round(float(v), 4))
                for col, v in enumerate(values, 3)
            ]
            for c in cells:
                c.font = self.regular_font
                c.border = self.border_thin
            if row_idx % 2 == 0:
                for c in cells:
                    c.fill = self.zebra_fill

        ws.freeze_panes = "A5"
        self._auto_fit_columns(ws)

    def _build_insights_tab(self, ws):
        ws.views.sheetView[0].showGridLines = True
        ws["A1"] = "Automated AI Dataset Insights"
        ws["A1"].font = self.title_font

        headers = ["Category", "Title", "Executive Summary", "Recommended Action", "Evidence Strength"]
        for col_idx, h in enumerate(headers, 1):
            cell = ws.cell(row=3, column=col_idx, value=h)
            cell.font = self.header_font
            cell.fill = self.header_fill

        for idx, ins in enumerate(self.data.ai_insights, 1):
            row_idx = 3 + idx
            c1 = ws.cell(row=row_idx, column=1, value=str(ins.get("category", "")).replace("_", " ").title())
            c2 = ws.cell(row=row_idx, column=2, value=str(ins.get("title", "")))
            c3 = ws.cell(row=row_idx, column=3, value=str(ins.get("summary", "")))
            c4 = ws.cell(row=row_idx, column=4, value=str(ins.get("recommended_action", "")))
            c5 = ws.cell(row=row_idx, column=5, value=str(ins.get("evidence_strength", "")).upper())
            for c in (c1, c2, c3, c4, c5):
                c.font = self.regular_font
                c.border = self.border_thin
            if row_idx % 2 == 0:
                for c in (c1, c2, c3, c4, c5):
                    c.fill = self.zebra_fill

        ws.freeze_panes = "A4"
        self._auto_fit_columns(ws)

    def _build_preview_tab(self, ws):
        ws.views.sheetView[0].showGridLines = True
        ws["A1"] = "Underlying Dataset Preview (First 10 Observations)"
        ws["A1"].font = self.title_font

        records = self.data.data_preview or []
        if not records:
            return

        headers = list(records[0].keys())
        for col_idx, h in enumerate(headers, 1):
            cell = ws.cell(row=3, column=col_idx, value=cell_value(h))
            cell.font = self.header_font
            cell.fill = self.header_fill

        for row_idx, r in enumerate(records, 4):
            for col_idx, h in enumerate(headers, 1):
                val = cell_value(r.get(h))
                cell = ws.cell(row=row_idx, column=col_idx, value=val)
                cell.font = self.regular_font
                cell.border = self.border_thin
                if row_idx % 2 == 0:
                    cell.fill = self.zebra_fill

        ws.freeze_panes = "A4"
        self._auto_fit_columns(ws)

