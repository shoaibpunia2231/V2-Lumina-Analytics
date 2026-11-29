"""
Phase 10: Professional Enterprise Excel (XLSX) Export Generator.

Constructs multi-worksheet analytical workbooks with frozen headers,
styled typography, alternating row shading, and auto-filters using openpyxl.
"""
import io
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from app.services.reports.data_collector import ReportDataBundle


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
        if self.data.quality or self.data.profiling:
            ws_quality = self.wb.create_sheet(title="Data Quality")
            self._build_quality_tab(ws_quality)

        # 3. Machine Learning Tab
        if self.data.ml_summary:
            ws_ml = self.wb.create_sheet(title="Machine Learning")
            self._build_ml_tab(ws_ml)

        # 4. Anomaly Tab
        if self.data.anomaly_summary:
            ws_anom = self.wb.create_sheet(title="Anomaly Detection")
            self._build_anomaly_tab(ws_anom)

        # 5. Forecasting Tab
        if self.data.forecast_summary:
            ws_fc = self.wb.create_sheet(title="Forecasting Results")
            self._build_forecast_tab(ws_fc)

        # 6. AI Insights Tab
        if self.data.ai_insights:
            ws_ins = self.wb.create_sheet(title="AI Insights")
            self._build_insights_tab(ws_ins)

        # 7. Data Preview Tab
        if self.data.data_preview:
            ws_prev = self.wb.create_sheet(title="Data Preview")
            self._build_preview_tab(ws_prev)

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
            ("Completeness Score", q.get("completeness_score", 100.0), "%"),
            ("Validity Score", q.get("validity_score", 100.0), "%"),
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
            c3 = ws.cell(row=row_idx, column=3, value=round(float(m.get("primary_metric_value", 0)), 4))
            c4 = ws.cell(row=row_idx, column=4, value=round(float(m.get("training_time_seconds", 0)), 2))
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
            c2 = ws.cell(row=row_idx, column=2, value=round(float(r.get("score", 0)), 4))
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

        headers = ["Timestamp", "Point Type", "Forecast Value", "Lower 95% Bound", "Upper 95% Bound"]
        for col_idx, h in enumerate(headers, 1):
            cell = ws.cell(row=4, column=col_idx, value=h)
            cell.font = self.header_font
            cell.fill = self.header_fill

        for idx, p in enumerate(fc.get("predictions_sample", []), 1):
            row_idx = 4 + idx
            c1 = ws.cell(row=row_idx, column=1, value=str(p.get("timestamp", "N/A")))
            c2 = ws.cell(row=row_idx, column=2, value=str(p.get("point_type", "forecast")).upper())
            c3 = ws.cell(row=row_idx, column=3, value=round(float(p.get("forecast_value", 0)), 2))
            c4 = ws.cell(row=row_idx, column=4, value=round(float(p.get("lower_bound", 0)), 2) if p.get("lower_bound") is not None else "")
            c5 = ws.cell(row=row_idx, column=5, value=round(float(p.get("upper_bound", 0)), 2) if p.get("upper_bound") is not None else "")
            for c in (c1, c2, c3, c4, c5):
                c.font = self.regular_font
                c.border = self.border_thin
            if row_idx % 2 == 0:
                for c in (c1, c2, c3, c4, c5):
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
            cell = ws.cell(row=3, column=col_idx, value=h)
            cell.font = self.header_font
            cell.fill = self.header_fill

        for row_idx, r in enumerate(records, 4):
            for col_idx, h in enumerate(headers, 1):
                val = r.get(h)
                cell = ws.cell(row=row_idx, column=col_idx, value=val)
                cell.font = self.regular_font
                cell.border = self.border_thin
                if row_idx % 2 == 0:
                    cell.fill = self.zebra_fill

        ws.freeze_panes = "A4"
        self._auto_fit_columns(ws)

