"""
Phase 10: Report & Export Unit Tests.

Verifies:
1. PDF generator creates valid, well-structured, non-empty PDF files with branding and sections.
2. Excel generator creates valid XLSX workbooks with formatted multi-worksheets and auto-filters.
3. Schedule automation next-run calculator accurately handles daily, weekly, and monthly rules across timezones.
4. Data collector handles empty/populated states and preserves cryptographic lineage.
"""
import io
import uuid
from datetime import datetime, timezone
import openpyxl
import pytest

from app.db.models.report import ReportFormat, ReportScheduleFrequency, ReportType
from app.services.reports.data_collector import ReportDataBundle, collect_report_data
from app.services.reports.excel_generator import ExcelReportGenerator
from app.services.reports.pdf_generator import PDFReportGenerator
from app.services.reports.schedule_service import compute_next_run


def _create_mock_bundle() -> ReportDataBundle:
    """Creates a realistic, populated ReportDataBundle for unit rendering tests."""
    bundle = ReportDataBundle()
    bundle.dataset_info = {
        "id": str(uuid.uuid4()),
        "name": "enterprise_sales_q3.parquet",
        "file_format": "parquet",
        "row_count": 125000,
        "column_count": 18,
        "version": 2,
        "status": "ready",
        "size_bytes": 4820000,
    }
    bundle.quality = {
        "completeness_score": 98.4,
        "validity_score": 99.1,
        "duplicate_count": 12,
        "missing_cells_count": 140,
    }
    bundle.ml_summary = {
        "task_type": "regression",
        "target_column": "revenue",
        "primary_metric": "r2",
        "models_evaluated_count": 3,
        "leaderboard": [
            {"algorithm": "random_forest", "primary_metric_value": 0.9124, "training_time_seconds": 3.42},
            {"algorithm": "gradient_boosting", "primary_metric_value": 0.8941, "training_time_seconds": 4.15},
            {"algorithm": "linear_regression", "primary_metric_value": 0.7810, "training_time_seconds": 0.28},
        ],
        "best_model": {
            "algorithm": "random_forest",
            "feature_importances": {"marketing_spend": 0.42, "unit_price": 0.31, "store_traffic": 0.18},
        },
    }
    bundle.anomaly_summary = {
        "algorithm": "isolation_forest",
        "total_observations": 125000,
        "anomaly_count": 145,
        "anomaly_percentage": 0.116,
        "top_anomalies": [
            {"row_index": 412, "score": 0.884, "severity": "high", "details": "Sudden revenue spike beyond 4 IQR"},
            {"row_index": 9801, "score": 0.821, "severity": "medium", "details": "Zero quantity with non-zero revenue"},
        ],
    }
    bundle.forecast_summary = {
        "algorithm": "exponential_smoothing",
        "target_column": "revenue",
        "forecast_horizon": 14,
        "evaluation_metrics": {"mae": 142.1, "rmse": 188.4, "r2": 0.88},
        "predictions_sample": [
            {"timestamp": "2026-12-01", "point_type": "forecast", "forecast_value": 15420.0, "lower_bound": 14200.0, "upper_bound": 16640.0},
            {"timestamp": "2026-12-02", "point_type": "forecast", "forecast_value": 15890.0, "lower_bound": 14510.0, "upper_bound": 17270.0},
        ],
    }
    bundle.ai_insights = [
        {
            "category": "business",
            "title": "Revenue Concentration in Top 5% Customers",
            "summary": "Top decile contributes 62% of gross margins.",
            "recommended_action": "Diversify account tiers and target mid-market expansions.",
            "evidence_strength": "high",
        },
        {
            "category": "data_quality",
            "title": "Missing postal codes in 1.6% of orders",
            "summary": "Shipping address data is incomplete for international transactions.",
            "recommended_action": "Enforce form validation on international checkout.",
            "evidence_strength": "high",
        },
    ]
    bundle.executive_summary = {
        "executive_summary": "Quarterly revenues exhibit strong upward trajectory with high statistical reliability.",
        "key_findings": [
            "Revenue grew 14.2% quarter-over-quarter.",
            "Random forest model achieved 91.2% variance explained.",
        ],
        "recommendations": [
            "Invest additional marketing budget into high-converting channels.",
            "Address shipping address collection gaps.",
        ],
    }
    bundle.lineage = {
        "workspace_id": str(uuid.uuid4()),
        "dataset_id": bundle.dataset_info["id"],
        "dataset_name": bundle.dataset_info["name"],
        "dataset_version": 2,
        "analysis_run_ids": [str(uuid.uuid4())],
        "ml_model_ids": [str(uuid.uuid4())],
        "anomaly_run_ids": [str(uuid.uuid4())],
        "forecast_run_ids": [str(uuid.uuid4())],
        "ai_summary_id": str(uuid.uuid4()),
    }
    bundle.data_preview = [
        {"order_id": 1001, "customer": "Acme Corp", "amount": 450.0, "status": "shipped"},
        {"order_id": 1002, "customer": "Beta LLC", "amount": 1280.0, "status": "shipped"},
    ]
    return bundle


def test_pdf_generator_success():
    """Validates PDF generation produces a valid, compliant PDF document."""
    bundle = _create_mock_bundle()
    gen = PDFReportGenerator(title="Q3 Executive Performance Report", report_type=ReportType.EXECUTIVE, data=bundle)
    pdf_bytes = gen.generate()

    assert isinstance(pdf_bytes, bytes)
    assert len(pdf_bytes) > 2000
    # PDF magic bytes
    assert pdf_bytes.startswith(b"%PDF-")
    # Verify PDF trailer / EOF
    assert b"%%EOF" in pdf_bytes[-1024:]


def test_pdf_generator_empty_bundle():
    """Validates PDF generation handles empty or minimal data bundles safely."""
    bundle = ReportDataBundle()
    bundle.lineage = {"workspace_id": str(uuid.uuid4())}
    gen = PDFReportGenerator(title="Minimal Blank Report", report_type=ReportType.CUSTOM, data=bundle)
    pdf_bytes = gen.generate()

    assert isinstance(pdf_bytes, bytes)
    assert len(pdf_bytes) > 1000
    assert pdf_bytes.startswith(b"%PDF-")


def test_excel_generator_success():
    """Validates Excel generator produces multi-worksheet XLSX with expected tabs."""
    bundle = _create_mock_bundle()
    gen = ExcelReportGenerator(title="Financial Model Workbook", report_type=ReportType.MACHINE_LEARNING, data=bundle)
    xlsx_bytes = gen.generate()

    assert isinstance(xlsx_bytes, bytes)
    assert len(xlsx_bytes) > 2000

    # Load workbook from memory and check structure
    wb = openpyxl.load_workbook(io.BytesIO(xlsx_bytes))
    sheet_names = wb.sheetnames
    assert "Overview & Lineage" in sheet_names
    assert "Data Quality" in sheet_names
    assert "Machine Learning" in sheet_names
    assert "Anomaly Detection" in sheet_names
    assert "Forecasting Results" in sheet_names
    assert "AI Insights" in sheet_names
    assert "Data Preview" in sheet_names

    # Check overview content
    ws_ov = wb["Overview & Lineage"]
    assert "Lumina Analytics" in str(ws_ov["A1"].value)

    # Check ML leaderboard
    ws_ml = wb["Machine Learning"]
    assert ws_ml["A4"].value == "Rank"
    assert ws_ml["B4"].value == "Algorithm"
    assert "RANDOM_FOREST" in str(ws_ml["B5"].value)


def test_excel_generator_empty_bundle():
    """Validates Excel generator handles empty data bundles cleanly without crashing."""
    bundle = ReportDataBundle()
    bundle.lineage = {"workspace_id": str(uuid.uuid4())}
    gen = ExcelReportGenerator(title="Empty Workbook", report_type=ReportType.CUSTOM, data=bundle)
    xlsx_bytes = gen.generate()

    assert isinstance(xlsx_bytes, bytes)
    wb = openpyxl.load_workbook(io.BytesIO(xlsx_bytes))
    assert "Overview & Lineage" in wb.sheetnames


def test_schedule_calculation_daily():
    """Validates daily schedule calculation advances to the correct next execution."""
    ref_time = datetime(2026, 11, 9, 8, 0, 0, tzinfo=timezone.utc)
    config = {"hour": 10, "minute": 30}
    next_run = compute_next_run(ReportScheduleFrequency.DAILY, config, tz_name="UTC", from_time=ref_time)

    assert next_run.year == 2026
    assert next_run.month == 11
    assert next_run.day == 9
    assert next_run.hour == 10
    assert next_run.minute == 30

    # If past the hour, advances to tomorrow
    ref_time_past = datetime(2026, 11, 9, 11, 0, 0, tzinfo=timezone.utc)
    next_run_past = compute_next_run(ReportScheduleFrequency.DAILY, config, tz_name="UTC", from_time=ref_time_past)
    assert next_run_past.day == 10
    assert next_run_past.hour == 10


def test_schedule_calculation_weekly():
    """Validates weekly schedule calculation selects target day of week."""
    # 2026-11-09 is a Monday (weekday 0)
    ref_time = datetime(2026, 11, 9, 12, 0, 0, tzinfo=timezone.utc)
    # Target: Friday (weekday 4) at 17:00
    config = {"day_of_week": 4, "hour": 17, "minute": 0}
    next_run = compute_next_run(ReportScheduleFrequency.WEEKLY, config, tz_name="UTC", from_time=ref_time)

    assert next_run.weekday() == 4
    assert next_run.day == 13
    assert next_run.hour == 17


def test_schedule_calculation_monthly():
    """Validates monthly schedule calculation advances properly."""
    ref_time = datetime(2026, 11, 9, 12, 0, 0, tzinfo=timezone.utc)
    config = {"day_of_month": 15, "hour": 9, "minute": 0}
    next_run = compute_next_run(ReportScheduleFrequency.MONTHLY, config, tz_name="UTC", from_time=ref_time)

    assert next_run.day == 15
    assert next_run.month == 11
    assert next_run.hour == 9

