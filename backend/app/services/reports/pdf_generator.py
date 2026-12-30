"""
Phase 10: Professional Enterprise PDF Report Generator.

Renders executive, analytical, EDA, statistical, machine learning, and anomaly
reports into high-fidelity, branded PDF documents with embedded Matplotlib
charts, correlation heatmaps, distributions, and structured tables using ReportLab.
"""
import io
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    HRFlowable,
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.graphics.shapes import Drawing, Rect, String as DString

from app.services.reports.chart_renderer import (
    render_anomaly_chart,
    render_categorical_chart,
    render_completeness_chart,
    render_correlation_heatmap,
    render_distributions_grid,
    render_forecast_chart,
    render_ml_chart,
)
from app.services.reports.data_collector import ReportDataBundle


def _clean_text(text: Optional[str]) -> str:
    """Sanitizes text for ReportLab Paragraph XML parsing and Latin-1 font safety."""
    if not text:
        return ""
    text = str(text)
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    text = text.replace("\u2018", "'").replace("\u2019", "'")
    text = text.replace("\u201c", '"').replace("\u201d", '"')
    text = text.replace("\u2013", "-").replace("\u2014", "--")
    text = text.encode("latin-1", "replace").decode("latin-1")
    return text


def _facts(*pairs: tuple) -> str:
    """'Label: <b>value</b>' items; the values are escaped, the bold tags are not."""
    return "  *  ".join(f"{label}: <b>{_clean_text(str(value))}</b>" for label, value in pairs)


def _num(value: Any, digits: int = 2) -> str:
    return "n/a" if value is None else f"{float(value):.{digits}f}"


def _percent(value: Any) -> str:
    return "not measured" if value is None else f"{float(value):.1f}%"


def _png_to_flowable(png_bytes: Optional[bytes], max_width: float = 500.0) -> Optional[Image]:
    """Converts raw PNG bytes into a proportionally scaled ReportLab Image flowable."""
    if not png_bytes:
        return None
    img = Image(io.BytesIO(png_bytes))
    if img.drawWidth > 0 and img.drawHeight > 0:
        scale = min(1.0, max_width / float(img.drawWidth))
        if img.drawWidth < max_width:
            scale = max_width / float(img.drawWidth)
        img.drawWidth = float(img.drawWidth) * scale
        img.drawHeight = float(img.drawHeight) * scale
    return img


class NumberedCanvas(canvas.Canvas):
    """
    Two-pass canvas to dynamically compute and render total page count
    ('Page X of Y') along with running headers and confidentiality footers.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_decorations(num_pages)
            super().showPage()
        super().save()

    def draw_page_decorations(self, page_count: int):
        if self._pageNumber == 1:
            return

        self.saveState()
        self.setFont("Helvetica", 8)
        self.setFillColor(colors.HexColor("#64748B"))

        self.drawString(54, 11 * 72 - 36, "Lumina Analytics  |  Enterprise Intelligence Report")
        self.setStrokeColor(colors.HexColor("#E2E8F0"))
        self.setLineWidth(0.5)
        self.line(54, 11 * 72 - 42, 8.5 * 72 - 54, 11 * 72 - 42)

        page_str = f"Page {self._pageNumber} of {page_count}"
        self.drawRightString(8.5 * 72 - 54, 36, page_str)
        self.drawString(54, 36, "CONFIDENTIAL  *  EVIDENCE-GROUNDED ANALYTICS")
        self.line(54, 46, 8.5 * 72 - 54, 46)

        self.restoreState()


class PDFReportGenerator:
    """Assembles flowables, Matplotlib charts, and tables into a cohesive enterprise PDF report."""

    def __init__(self, title: str, report_type: str, data: ReportDataBundle):
        self.title = title
        self.report_type = report_type
        self.data = data
        self.styles = getSampleStyleSheet()
        self._section_num = 1
        self._setup_custom_styles()

    def _next_num(self) -> int:
        n = self._section_num
        self._section_num += 1
        return n

    def _setup_custom_styles(self):
        primary_color = colors.HexColor("#111827")
        slate_color = colors.HexColor("#334155")
        indigo_color = colors.HexColor("#4F46E5")

        self.styles.add(ParagraphStyle(
            name="ReportCoverTitle",
            fontName="Helvetica-Bold",
            fontSize=26,
            leading=32,
            textColor=primary_color,
            spaceAfter=10,
        ))
        self.styles.add(ParagraphStyle(
            name="ReportCoverSubtitle",
            fontName="Helvetica",
            fontSize=12,
            leading=17,
            textColor=indigo_color,
            spaceAfter=22,
        ))
        self.styles.add(ParagraphStyle(
            name="ReportCoverMeta",
            fontName="Helvetica",
            fontSize=9,
            leading=14,
            textColor=slate_color,
        ))
        self.styles.add(ParagraphStyle(
            name="ReportSectionHeading",
            fontName="Helvetica-Bold",
            fontSize=15,
            leading=19,
            textColor=primary_color,
            spaceBefore=12,
            spaceAfter=6,
            keepWithNext=True,
        ))
        self.styles.add(ParagraphStyle(
            name="ReportSubHeading",
            fontName="Helvetica-Bold",
            fontSize=11,
            leading=15,
            textColor=colors.HexColor("#0EA5A4"),
            spaceBefore=8,
            spaceAfter=4,
            keepWithNext=True,
        ))
        self.styles.add(ParagraphStyle(
            name="ReportBody",
            fontName="Helvetica",
            fontSize=9.5,
            leading=14,
            textColor=slate_color,
            spaceAfter=7,
        ))
        self.styles.add(ParagraphStyle(
            name="ReportBullet",
            fontName="Helvetica",
            fontSize=9,
            leading=13,
            textColor=slate_color,
            leftIndent=15,
            firstLineIndent=-10,
            spaceAfter=4,
        ))
        self.styles.add(ParagraphStyle(
            name="TableHeader",
            fontName="Helvetica-Bold",
            fontSize=8,
            leading=10.5,
            textColor=colors.white,
            alignment=0,
        ))
        self.styles.add(ParagraphStyle(
            name="TableCell",
            fontName="Helvetica",
            fontSize=7.8,
            leading=10.5,
            textColor=primary_color,
            alignment=0,
        ))
        self.styles.add(ParagraphStyle(
            name="TableCellMuted",
            fontName="Helvetica",
            fontSize=7.3,
            leading=10,
            textColor=colors.HexColor("#64748B"),
        ))

    def _standard_table_style(self) -> TableStyle:
        return TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#111827")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
            ("TOPPADDING", (0, 0), (-1, -1), 4.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ])

    def generate(self) -> bytes:
        """Compiles and returns the binary PDF bytes."""
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=letter,
            leftMargin=54,
            rightMargin=54,
            topMargin=54,
            bottomMargin=54,
        )

        data, wants = self.data, self.data.wants
        story: List[Any] = []
        if wants("cover"):
            self._build_cover_page(story)
            story.append(PageBreak())

        # Section, whether it has content, how to draw it, and what to say when a chosen one is empty.
        summary = data.executive_summary or {}
        sections = [
            ("executive_summary", summary, self._build_executive_summary_section, "Executive Summary",
             "The executive summary was switched off for this report, or no dataset was chosen."),
            ("dataset_overview", data.dataset_info or data.schema_columns or data.data_preview,
             self._build_dataset_overview_section, "Dataset Overview", "No dataset was chosen for this report."),
            ("data_quality", data.quality or data.profiling or data.column_completeness,
             self._build_data_quality_section, "Data Quality", "No quality results are available."),
            ("eda", data.histograms or data.categorical_stats, self._build_eda_visuals_section,
             "Exploratory Data Analysis", "The dataset has no columns that can be charted."),
            ("statistical_analysis", data.numeric_stats or data.correlation_matrix, self._build_statistics_correlation_section,
             "Statistical Summary", "The dataset has no numeric columns, so there are no statistics."),
            ("anomaly_detection", data.anomaly_summary, self._build_anomaly_section, "Anomaly Detection",
             "No anomaly detection has been run for this dataset version yet. Run it, then generate this report again."),
            ("machine_learning", data.ml_summary, self._build_machine_learning_section, "Machine Learning",
             "No model has been trained for this dataset version yet. Train one, then generate this report again."),
            ("forecasting", data.forecast_summary, self._build_forecasting_section, "Forecasting",
             "No forecast has been made for this dataset version yet. Create one, then generate this report again."),
            ("ai_insights", data.ai_insights, self._build_ai_insights_section, "AI Insights",
             "No insights are stored for this dataset version, or they were switched off for this report."),
            ("recommendations", self._recommendations(), self._build_recommendations_section, "Recommendations",
             "No recommendations are available for this dataset version."),
        ]
        for section_id, content, build, title, empty in sections:
            if not wants(section_id):
                continue
            if content:
                build(story)
            elif data.included_sections is not None:
                self._build_empty_section(story, title, empty)

        if wants("methodology") or not story:
            self._build_governance_lineage_section(story)

        doc.build(story, canvasmaker=NumberedCanvas)
        buffer.seek(0)
        return buffer.getvalue()

    def _recommendations(self) -> List[str]:
        """Recommendations of the summary, then the actions suggested by the insights."""
        found = (self.data.executive_summary or {}).get("recommendations") or []
        found = [found] if isinstance(found, str) else [str(item) for item in found]
        found += [str(i["recommended_action"]) for i in self.data.ai_insights if i.get("recommended_action")]
        return list(dict.fromkeys(found))[:10]

    def _build_recommendations_section(self, story: List[Any]):
        num = self._next_num()
        story.append(Paragraph(f"{num}. Recommendations", self.styles["ReportSectionHeading"]))
        story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#CBD5E1"), spaceAfter=8))
        for item in self._recommendations():
            story.append(Paragraph(f"- {_clean_text(item)}", self.styles["ReportBullet"]))
        story.append(Spacer(1, 12))

    def _build_empty_section(self, story: List[Any], title: str, message: str):
        """A chosen section without results says so instead of silently missing."""
        num = self._next_num()
        story.append(KeepTogether([
            Paragraph(f"{num}. {title}", self.styles["ReportSectionHeading"]),
            HRFlowable(width="100%", thickness=1, color=colors.HexColor("#CBD5E1"), spaceAfter=8),
            Paragraph(message, self.styles["ReportBody"]),
            Spacer(1, 12),
        ]))

    def _build_cover_page(self, story: List[Any]):
        story.append(Spacer(1, 36))
        story.append(Paragraph(
            "<b>LUMINA ANALYTICS</b>  |  DATA INTELLIGENCE",
            ParagraphStyle(
                name="BrandPill",
                fontName="Helvetica-Bold",
                fontSize=10,
                leading=14,
                textColor=colors.HexColor("#4F46E5"),
                spaceAfter=14,
            ),
        ))

        story.append(Paragraph(_clean_text(self.title), self.styles["ReportCoverTitle"]))
        sub = f"Type: {self.report_type}  *  Automated Intelligence Artifact"
        story.append(Paragraph(_clean_text(sub), self.styles["ReportCoverSubtitle"]))

        story.append(HRFlowable(
            width="100%",
            thickness=2,
            color=colors.HexColor("#4F46E5"),
            spaceBefore=0,
            spaceAfter=24,
        ))

        ds_info = self.data.dataset_info or {}
        ds_name = ds_info.get("name") or "Workspace Analytics"
        ds_ver = ds_info.get("version") or 1
        rows_cnt = ds_info.get("row_count") or 0
        cols_cnt = ds_info.get("column_count") or len(self.data.schema_columns) or 0
        comp_score = (self.data.quality or {}).get("completeness_score")
        now_str = datetime.now(timezone.utc).strftime("%B %d, %Y - %H:%M UTC")

        # KPI Strip on Cover
        kpi_data = [[
            Paragraph(f"<b>{rows_cnt:,}</b><br/><font size='7.5' color='#64748B'>TOTAL RECORDS</font>", self.styles["ReportCoverMeta"]),
            Paragraph(f"<b>{cols_cnt}</b><br/><font size='7.5' color='#64748B'>FEATURES / COLUMNS</font>", self.styles["ReportCoverMeta"]),
            Paragraph(f"<b>{_percent(comp_score)}</b><br/><font size='7.5' color='#64748B'>COMPLETENESS</font>", self.styles["ReportCoverMeta"]),
            Paragraph(f"<b>{len(self.data.histograms)} / {len(self.data.categorical_stats)}</b><br/><font size='7.5' color='#64748B'>NUM / CAT CHARTS</font>", self.styles["ReportCoverMeta"]),
        ]]
        kpi_table = Table(kpi_data, colWidths=[126, 126, 126, 126])
        kpi_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFC")),
            ("BOX", (0, 0), (-1, -1), 0.75, colors.HexColor("#CBD5E1")),
            ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
            ("TOPPADDING", (0, 0), (-1, -1), 10),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ]))
        story.append(kpi_table)
        story.append(Spacer(1, 18))

        meta_data = [
            [Paragraph("<b>Dataset:</b>", self.styles["ReportCoverMeta"]), Paragraph(_clean_text(f"{ds_name} (v{ds_ver})"), self.styles["ReportCoverMeta"])],
            [Paragraph("<b>Generated:</b>", self.styles["ReportCoverMeta"]), Paragraph(_clean_text(now_str), self.styles["ReportCoverMeta"])],
            [Paragraph("<b>Platform:</b>", self.styles["ReportCoverMeta"]), Paragraph("Lumina SaaS Medallion Lakehouse Engine", self.styles["ReportCoverMeta"])],
            [Paragraph("<b>Included Visuals:</b>", self.styles["ReportCoverMeta"]), Paragraph("Distributions, Correlation Heatmap, Quality Bars, Statistical Tables" if self.data.include_charts else "Tabular Metrics & Lineage", self.styles["ReportCoverMeta"])],
        ]
        meta_table = Table(meta_data, colWidths=[120, 384])
        meta_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.white),
            ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
            ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
            ("TOPPADDING", (0, 0), (-1, -1), 8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ("LEFTPADDING", (0, 0), (-1, -1), 12),
        ]))
        story.append(meta_table)

    def _build_executive_summary_section(self, story: List[Any]):
        num = self._next_num()
        story.append(Paragraph(f"{num}. Executive Summary", self.styles["ReportSectionHeading"]))
        story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#CBD5E1"), spaceAfter=8))

        es = self.data.executive_summary or {}
        if es.get("executive_summary"):
            story.append(Paragraph(_clean_text(es["executive_summary"]), self.styles["ReportBody"]))

        if es.get("key_findings"):
            story.append(Paragraph("Key Analytical Findings", self.styles["ReportSubHeading"]))
            findings = es["key_findings"]
            if isinstance(findings, list):
                for f in findings:
                    txt = f.get("finding", str(f)) if isinstance(f, dict) else str(f)
                    story.append(Paragraph(f"* {_clean_text(txt)}", self.styles["ReportBullet"]))
            elif isinstance(findings, str):
                story.append(Paragraph(_clean_text(findings), self.styles["ReportBody"]))

        story.append(Spacer(1, 12))

    def _build_dataset_overview_section(self, story: List[Any]):
        num = self._next_num()
        story.append(Paragraph(f"{num}. Dataset Overview, Schema & Sample Records", self.styles["ReportSectionHeading"]))
        story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#CBD5E1"), spaceAfter=8))

        if self.data.dataset_info:
            ds = self.data.dataset_info
            overview_rows = [
                [Paragraph("<b>Metric</b>", self.styles["TableHeader"]), Paragraph("<b>Value</b>", self.styles["TableHeader"])],
                [Paragraph("Dataset Display Name", self.styles["TableCell"]), Paragraph(_clean_text(ds.get("name")), self.styles["TableCell"])],
                [Paragraph("Active Version", self.styles["TableCell"]), Paragraph(f"v{ds.get('version', 1)}", self.styles["TableCell"])],
                [Paragraph("Format / Storage", self.styles["TableCell"]), Paragraph(str(ds.get("file_format", "parquet")).upper(), self.styles["TableCell"])],
                [Paragraph("Total Row Count", self.styles["TableCell"]), Paragraph(f"{(ds.get('row_count') or 0):,}", self.styles["TableCell"])],
                [Paragraph("Column Count", self.styles["TableCell"]), Paragraph(str(ds.get("column_count") or len(self.data.schema_columns)), self.styles["TableCell"])],
                [Paragraph("File Size", self.styles["TableCell"]), Paragraph(f"{(ds.get('size_bytes') or 0) / 1024:.1f} KB", self.styles["TableCell"])],
            ]
            t = Table(overview_rows, colWidths=[200, 304])
            t.setStyle(self._standard_table_style())
            story.append(t)
            story.append(Spacer(1, 10))

        # Schema table
        if self.data.schema_columns:
            story.append(Paragraph("Column Schema & Cardinality", self.styles["ReportSubHeading"]))
            s_rows = [[
                Paragraph("<b>Column</b>", self.styles["TableHeader"]),
                Paragraph("<b>Data Type</b>", self.styles["TableHeader"]),
                Paragraph("<b>Non-Null</b>", self.styles["TableHeader"]),
                Paragraph("<b>Nulls</b>", self.styles["TableHeader"]),
                Paragraph("<b>Distinct</b>", self.styles["TableHeader"]),
                Paragraph("<b>Completeness</b>", self.styles["TableHeader"]),
            ]]
            for col in self.data.schema_columns[:20]:
                s_rows.append([
                    Paragraph(_clean_text(col.get("column", "")), self.styles["TableCell"]),
                    Paragraph(_clean_text(col.get("dtype", "")), self.styles["TableCellMuted"]),
                    Paragraph(f"{int(col.get('non_null', 0)):,}", self.styles["TableCell"]),
                    Paragraph(f"{int(col.get('null_count', 0)):,}", self.styles["TableCell"]),
                    Paragraph(f"{int(col.get('distinct_count', 0)):,}", self.styles["TableCell"]),
                    Paragraph(f"{float(col.get('completeness_pct', 100.0)):.1f}%", self.styles["TableCell"]),
                ])
            st = Table(s_rows, colWidths=[124, 80, 75, 65, 75, 85])
            st.setStyle(self._standard_table_style())
            story.append(st)
            story.append(Spacer(1, 10))

        # Sample Data Preview table (first 6 columns x 6 rows)
        if self.data.data_preview:
            sample_cols = list(self.data.data_preview[0].keys())[:6]
            if sample_cols:
                story.append(Paragraph("Sample Data Records (First 6 Rows)", self.styles["ReportSubHeading"]))
                col_w = 504.0 / len(sample_cols)
                p_rows = [[Paragraph(f"<b>{_clean_text(c[:14])}</b>", self.styles["TableHeader"]) for c in sample_cols]]
                for rec in self.data.data_preview[:6]:
                    p_rows.append([
                        Paragraph(_clean_text(str(rec.get(c, ""))[:18]), self.styles["TableCellMuted"])
                        for c in sample_cols
                    ])
                pt = Table(p_rows, colWidths=[col_w] * len(sample_cols))
                pt.setStyle(self._standard_table_style())
                story.append(pt)
                story.append(Spacer(1, 12))

    def _build_data_quality_section(self, story: List[Any]):
        num = self._next_num()
        story.append(Paragraph(f"{num}. Data Quality & Completeness Analysis", self.styles["ReportSectionHeading"]))
        story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#CBD5E1"), spaceAfter=8))

        q = self.data.quality or {}
        comp_score = q.get("completeness_score")

        q_rows = [
            [Paragraph("<b>Quality Dimension</b>", self.styles["TableHeader"]), Paragraph("<b>Score / Value</b>", self.styles["TableHeader"])],
            [Paragraph("Overall Completeness Score", self.styles["TableCell"]), Paragraph(_percent(comp_score), self.styles["TableCell"])],
            [Paragraph("Uniqueness Score", self.styles["TableCell"]), Paragraph(_percent(q.get("uniqueness_score")), self.styles["TableCell"])],
            [Paragraph("Validity Score", self.styles["TableCell"]), Paragraph(_percent(q.get("validity_score")), self.styles["TableCell"])],
            [Paragraph("Consistency Score", self.styles["TableCell"]), Paragraph(_percent(q.get("consistency_score")), self.styles["TableCell"])],
            [Paragraph("Duplicate Rows Detected", self.styles["TableCell"]), Paragraph(f"{int(q.get('duplicate_count', 0)):,}", self.styles["TableCell"])],
            [Paragraph("Missing Value Cells", self.styles["TableCell"]), Paragraph(f"{int(q.get('missing_cells_count', 0)):,}", self.styles["TableCell"])],
        ]
        t = Table(q_rows, colWidths=[250, 254])
        t.setStyle(self._standard_table_style())
        story.append(t)

        # Completeness bar or Matplotlib column completeness chart
        if self.data.include_charts and self.data.column_completeness:
            png = render_completeness_chart(self.data.column_completeness)
            flow = _png_to_flowable(png, max_width=495)
            if flow:
                story.append(Spacer(1, 10))
                story.append(flow)
        elif comp_score is not None:
            drawing = Drawing(504, 50)
            drawing.add(Rect(0, 20, 504, 18, fillColor=colors.HexColor("#E2E8F0"), strokeColor=None))
            fill_width = max(5, int(504 * (min(100.0, comp_score) / 100.0)))
            drawing.add(Rect(0, 20, fill_width, 18, fillColor=colors.HexColor("#0EA5A4"), strokeColor=None))
            drawing.add(DString(10, 25, f"Data Completeness: {comp_score:.1f}%", fontName="Helvetica-Bold", fontSize=8.5, fillColor=colors.white))
            story.append(Spacer(1, 8))
            story.append(drawing)

        story.append(Spacer(1, 12))

    def _build_eda_visuals_section(self, story: List[Any]):
        num = self._next_num()
        story.append(Paragraph(f"{num}. Exploratory Data Analysis (Distributions & Charts)", self.styles["ReportSectionHeading"]))
        story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#CBD5E1"), spaceAfter=8))

        story.append(Paragraph(
            _clean_text(
                f"Visual density distributions across {len(self.data.histograms)} numeric features "
                f"(dashed indigo line = mean, solid amber line = median) and {len(self.data.categorical_stats)} categorical features."
            ),
            self.styles["ReportBody"],
        ))

        if self.data.include_charts and self.data.histograms:
            dist_png = render_distributions_grid(self.data.histograms)
            dist_img = _png_to_flowable(dist_png, max_width=500)
            if dist_img:
                story.append(dist_img)
                story.append(Spacer(1, 10))

        if self.data.include_charts and self.data.categorical_stats:
            cat_png = render_categorical_chart(self.data.categorical_stats)
            cat_img = _png_to_flowable(cat_png, max_width=500)
            if cat_img:
                story.append(cat_img)
                story.append(Spacer(1, 10))

    def _build_statistics_correlation_section(self, story: List[Any]):
        num = self._next_num()
        story.append(Paragraph(f"{num}. Statistical Summary & Correlation Matrix", self.styles["ReportSectionHeading"]))
        story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#CBD5E1"), spaceAfter=8))

        if self.data.numeric_stats:
            story.append(Paragraph("Numeric Descriptive Statistics", self.styles["ReportSubHeading"]))
            st_rows = [[
                Paragraph("<b>Feature</b>", self.styles["TableHeader"]),
                Paragraph("<b>Count</b>", self.styles["TableHeader"]),
                Paragraph("<b>Mean</b>", self.styles["TableHeader"]),
                Paragraph("<b>Std Dev</b>", self.styles["TableHeader"]),
                Paragraph("<b>Min</b>", self.styles["TableHeader"]),
                Paragraph("<b>Median</b>", self.styles["TableHeader"]),
                Paragraph("<b>Max</b>", self.styles["TableHeader"]),
                Paragraph("<b>Skew</b>", self.styles["TableHeader"]),
            ]]
            for s in self.data.numeric_stats[:15]:
                st_rows.append([
                    Paragraph(_clean_text(s["column"][:16]), self.styles["TableCell"]),
                    Paragraph(str(s["count"]), self.styles["TableCell"]),
                    Paragraph(f"{s['mean']:.2f}", self.styles["TableCell"]),
                    Paragraph(f"{s['std']:.2f}", self.styles["TableCell"]),
                    Paragraph(f"{s['min']:.2f}", self.styles["TableCellMuted"]),
                    Paragraph(f"{s['median']:.2f}", self.styles["TableCell"]),
                    Paragraph(f"{s['max']:.2f}", self.styles["TableCellMuted"]),
                    Paragraph(f"{s['skewness']:.2f}", self.styles["TableCellMuted"]),
                ])
            st = Table(st_rows, colWidths=[98, 48, 60, 60, 56, 62, 62, 58])
            st.setStyle(self._standard_table_style())
            story.append(st)
            story.append(Spacer(1, 10))

        if self.data.correlation_matrix:
            if self.data.include_charts:
                corr_png = render_correlation_heatmap(self.data.correlation_matrix)
                corr_img = _png_to_flowable(corr_png, max_width=490)
                if corr_img:
                    story.append(Paragraph("Pearson Correlation Heatmap", self.styles["ReportSubHeading"]))
                    story.append(corr_img)
                    story.append(Spacer(1, 10))

            top_pairs = self.data.correlation_matrix.get("top_pairs") or []
            if top_pairs:
                story.append(Paragraph("Strongest Linear Correlations", self.styles["ReportSubHeading"]))
                p_rows = [[
                    Paragraph("<b>Feature 1</b>", self.styles["TableHeader"]),
                    Paragraph("<b>Feature 2</b>", self.styles["TableHeader"]),
                    Paragraph("<b>Pearson r</b>", self.styles["TableHeader"]),
                ]]
                for p in top_pairs[:6]:
                    p_rows.append([
                        Paragraph(_clean_text(p["column_1"]), self.styles["TableCell"]),
                        Paragraph(_clean_text(p["column_2"]), self.styles["TableCell"]),
                        Paragraph(f"{p['correlation']:.4f}", self.styles["TableCell"]),
                    ])
                pt = Table(p_rows, colWidths=[190, 190, 124])
                pt.setStyle(self._standard_table_style())
                story.append(pt)
                story.append(Spacer(1, 12))

    def _build_machine_learning_section(self, story: List[Any]):
        num = self._next_num()
        story.append(Paragraph(f"{num}. Machine Learning & Model Evaluation", self.styles["ReportSectionHeading"]))
        story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#CBD5E1"), spaceAfter=8))

        ml = self.data.ml_summary or {}
        story.append(Paragraph(
            _facts(
                ("Task", str(ml.get("task_type", "N/A")).title()),
                ("Target", ml.get("target_column", "N/A")),
                ("Evaluated Models", ml.get("models_evaluated_count", 0)),
            ),
            self.styles["ReportBody"],
        ))

        if self.data.include_charts:
            ml_png = render_ml_chart(ml)
            ml_img = _png_to_flowable(ml_png, max_width=495)
            if ml_img:
                story.append(ml_img)
                story.append(Spacer(1, 8))

        leaderboard = ml.get("leaderboard", [])
        if leaderboard:
            l_rows = [[
                Paragraph("<b>Algorithm</b>", self.styles["TableHeader"]),
                Paragraph("<b>Primary Metric</b>", self.styles["TableHeader"]),
                Paragraph("<b>Training Time (s)</b>", self.styles["TableHeader"]),
            ]]
            for m in leaderboard[:6]:
                l_rows.append([
                    Paragraph(_clean_text(str(m.get("algorithm", "")).upper()), self.styles["TableCell"]),
                    Paragraph(_num(m.get("primary_metric_value"), 4), self.styles["TableCell"]),
                    Paragraph(_num(m.get("training_time_seconds")), self.styles["TableCell"]),
                ])
            t = Table(l_rows, colWidths=[204, 150, 150])
            t.setStyle(self._standard_table_style())
            story.append(t)

        story.append(Spacer(1, 12))

    def _build_anomaly_section(self, story: List[Any]):
        num = self._next_num()
        story.append(Paragraph(f"{num}. Anomaly Detection & Outlier Analysis", self.styles["ReportSectionHeading"]))
        story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#CBD5E1"), spaceAfter=8))

        an = self.data.anomaly_summary or {}
        story.append(Paragraph(
            _facts(
                ("Algorithm", str(an.get("algorithm", "N/A")).upper()),
                ("Total Examined", f"{(an.get('total_observations') or 0):,}"),
                ("Flagged Outliers", f"{an.get('anomaly_count', 0)} ({float(an.get('anomaly_percentage') or 0):.2f}%)"),
            ),
            self.styles["ReportBody"],
        ))

        if self.data.include_charts:
            an_png = render_anomaly_chart(an)
            an_img = _png_to_flowable(an_png, max_width=490)
            if an_img:
                story.append(an_img)
                story.append(Spacer(1, 8))

        top_anomalies = an.get("top_anomalies", [])
        if top_anomalies:
            a_rows = [[
                Paragraph("<b>Row Index</b>", self.styles["TableHeader"]),
                Paragraph("<b>Score</b>", self.styles["TableHeader"]),
                Paragraph("<b>Severity</b>", self.styles["TableHeader"]),
                Paragraph("<b>Reason / Details</b>", self.styles["TableHeader"]),
            ]]
            for r in top_anomalies[:6]:
                a_rows.append([
                    Paragraph(str(r.get("row_index", 0)), self.styles["TableCell"]),
                    Paragraph(f"{float(r.get('score') or 0):.3f}", self.styles["TableCell"]),
                    Paragraph(_clean_text(str(r.get("severity", "medium")).upper()), self.styles["TableCell"]),
                    Paragraph(_clean_text(str(r.get("details", ""))), self.styles["TableCellMuted"]),
                ])
            t = Table(a_rows, colWidths=[80, 80, 80, 264])
            t.setStyle(self._standard_table_style())
            story.append(t)

        story.append(Spacer(1, 12))

    def _build_forecasting_section(self, story: List[Any]):
        num = self._next_num()
        story.append(Paragraph(f"{num}. Time-Series Forecasting Results", self.styles["ReportSectionHeading"]))
        story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#CBD5E1"), spaceAfter=8))

        fc = self.data.forecast_summary or {}
        story.append(Paragraph(
            _facts(
                ("Target", fc.get("target_column", "N/A")),
                ("Algorithm", str(fc.get("algorithm", "N/A")).upper()),
                ("Horizon", f"{fc.get('forecast_horizon', 0)} periods"),
            ),
            self.styles["ReportBody"],
        ))

        if self.data.include_charts:
            fc_png = render_forecast_chart(fc)
            fc_img = _png_to_flowable(fc_png, max_width=495)
            if fc_img:
                story.append(fc_img)
                story.append(Spacer(1, 8))

        samples = fc.get("predictions_sample", [])
        if samples:
            f_rows = [[
                Paragraph("<b>Timestamp</b>", self.styles["TableHeader"]),
                Paragraph("<b>Point Type</b>", self.styles["TableHeader"]),
                Paragraph("<b>Observed</b>", self.styles["TableHeader"]),
                Paragraph("<b>Forecast</b>", self.styles["TableHeader"]),
                Paragraph("<b>Lower 95%</b>", self.styles["TableHeader"]),
                Paragraph("<b>Upper 95%</b>", self.styles["TableHeader"]),
            ]]
            # Upcoming values matter most here; the chart shows the observed history.
            upcoming = [p for p in samples if p.get("point_type") != "historical"] or samples
            for p in upcoming[:12]:
                f_rows.append([
                    Paragraph(_clean_text(p.get("timestamp", "N/A")[:10] if p.get("timestamp") else "N/A"), self.styles["TableCell"]),
                    Paragraph(_clean_text(p.get("point_type", "forecast")), self.styles["TableCell"]),
                    Paragraph(_num(p.get("actual_value")), self.styles["TableCell"]),
                    Paragraph(_num(p.get("forecast_value")), self.styles["TableCell"]),
                    Paragraph(_num(p.get("lower_bound")), self.styles["TableCellMuted"]),
                    Paragraph(_num(p.get("upper_bound")), self.styles["TableCellMuted"]),
                ])
            t = Table(f_rows, colWidths=[94, 82, 82, 82, 82, 82])
            t.setStyle(self._standard_table_style())
            story.append(t)

        story.append(Spacer(1, 12))

    def _build_ai_insights_section(self, story: List[Any]):
        num = self._next_num()
        story.append(Paragraph(f"{num}. Automated AI Insights & Findings", self.styles["ReportSectionHeading"]))
        story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#CBD5E1"), spaceAfter=8))

        for ins in self.data.ai_insights[:6]:
            cat_tag = str(ins.get("category", "General")).replace("_", " ").title()
            title = ins.get("title", "Insight Finding")
            summary = ins.get("summary", "")
            action = ins.get("recommended_action", "")

            story.append(Paragraph(_facts((f"[{_clean_text(cat_tag)}]", title)), self.styles["ReportSubHeading"]))
            story.append(Paragraph(_clean_text(summary), self.styles["ReportBody"]))
            if action and not self.data.wants("recommendations"):
                story.append(Paragraph(f"<b>Recommended Action:</b> {_clean_text(action)}", self.styles["ReportBullet"]))
            story.append(Spacer(1, 5))

        story.append(Spacer(1, 10))

    def _build_governance_lineage_section(self, story: List[Any]):
        num = self._next_num()
        story.append(KeepTogether([
            Paragraph(f"{num}. Data Lineage & Governance Audit Trail", self.styles["ReportSectionHeading"]),
            HRFlowable(width="100%", thickness=1, color=colors.HexColor("#CBD5E1"), spaceAfter=8),
            Paragraph(
                "All charts, summary statistics, and conclusions in this report are grounded in deterministic computation on Lakehouse artifacts.",
                self.styles["ReportBody"],
            ),
        ]))

        lin = self.data.lineage
        l_rows = [
            [Paragraph("<b>Lineage Artifact</b>", self.styles["TableHeader"]), Paragraph("<b>Execution Reference ID</b>", self.styles["TableHeader"])],
            [Paragraph("Workspace ID", self.styles["TableCell"]), Paragraph(str(lin.get("workspace_id")), self.styles["TableCellMuted"])],
            [Paragraph("Dataset ID / Version", self.styles["TableCell"]), Paragraph(f"{lin.get('dataset_id', 'N/A')} (v{lin.get('dataset_version', 1)})", self.styles["TableCellMuted"])],
            [Paragraph("Analysis Runs", self.styles["TableCell"]), Paragraph(", ".join(lin.get("analysis_run_ids", [])[:3]) or "Live Computation", self.styles["TableCellMuted"])],
            [Paragraph("ML Model Evaluated IDs", self.styles["TableCell"]), Paragraph(", ".join(lin.get("ml_model_ids", [])[:3]) or "None", self.styles["TableCellMuted"])],
            [Paragraph("Anomaly Run ID", self.styles["TableCell"]), Paragraph(", ".join(lin.get("anomaly_run_ids", [])) or "None", self.styles["TableCellMuted"])],
            [Paragraph("Forecast Run ID", self.styles["TableCell"]), Paragraph(", ".join(lin.get("forecast_run_ids", [])) or "None", self.styles["TableCellMuted"])],
            [Paragraph("Executive Summary ID", self.styles["TableCell"]), Paragraph(str(lin.get("ai_summary_id") or "Deterministic Grounded"), self.styles["TableCellMuted"])],
        ]
        t = Table(l_rows, colWidths=[180, 324])
        t.setStyle(self._standard_table_style())
        story.append(t)
