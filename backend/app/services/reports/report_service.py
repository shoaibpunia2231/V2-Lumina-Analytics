"""
Phase 10: Report Service and Lifecycle Orchestrator.

Manages report creation, background asynchronous compilation, versioning,
storage artifact persistence, and lineage tracking.
"""
import hashlib
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import desc

from app.core.config import settings
from app.core.errors import public_error
from app.core.logging import logger
from app.db.models.report import (
    Report,
    ReportFormat,
    ReportSchedule,
    ReportSectionId,
    ReportStatus,
    ReportType,
    ReportVersion,
)
from app.db.models.dataset import Dataset
from app.db.session import SessionLocal
from app.schemas.report import (
    ReportConfiguration,
    ReportCreateRequest,
    ReportPreviewResponse,
    ReportPreviewSection,
    ReportSectionConfig,
    ReportUpdateRequest,
)
from app.services.reports.data_collector import collect_report_data
from app.services.reports.excel_generator import ExcelReportGenerator
from app.services.reports.pdf_generator import PDFReportGenerator
from app.services.storage import get_storage_service


def _percent(value: Optional[float]) -> str:
    return "not measured" if value is None else f"{float(value):.1f}%"


def _get_default_sections(report_types: List[str]) -> List[ReportSectionConfig]:
    """The standard sections of the selected report types, in reading order and without repeats."""
    chosen = set(report_types)

    def wanted(*types: str) -> bool:
        return bool(chosen & {*types, ReportType.CUSTOM})

    sections = [
        (ReportSectionId.COVER, "Cover Page", True),
        (ReportSectionId.EXECUTIVE_SUMMARY, "Executive Summary", True),
        (ReportSectionId.DATASET_OVERVIEW, "Dataset Overview", True),
        (ReportSectionId.DATA_QUALITY, "Data Quality & Profiling", wanted(ReportType.DATASET_ANALYSIS)),
        (ReportSectionId.EDA, "Exploratory Data Analysis", wanted(ReportType.DATASET_ANALYSIS)),
        (ReportSectionId.STATISTICAL_ANALYSIS, "Statistical Tests & Correlations", wanted(ReportType.STATISTICAL_ANALYSIS)),
        (ReportSectionId.ANOMALY_DETECTION, "Anomaly Detection Outliers", wanted(ReportType.ANOMALY_DETECTION)),
        (ReportSectionId.MACHINE_LEARNING, "AutoML Model Leaderboard", wanted(ReportType.MACHINE_LEARNING)),
        (ReportSectionId.FORECASTING, "Time-Series Forecasting", wanted(ReportType.FORECASTING)),
        (ReportSectionId.AI_INSIGHTS, "AI Insights & Findings", wanted(ReportType.EXECUTIVE)),
        (ReportSectionId.RECOMMENDATIONS, "Strategic Recommendations", wanted(ReportType.EXECUTIVE)),
        (ReportSectionId.METHODOLOGY, "Data Lineage & Governance", True),
    ]
    return [
        ReportSectionConfig(section_id=section_id, title=title, order=order, visible=True)
        for order, (section_id, title) in enumerate([(i, t) for i, t, included in sections if included], 1)
    ]


def _type_label(report: Report) -> str:
    """The report types as shown on the cover, for example "Forecasting, Machine Learning"."""
    types = (report.configuration or {}).get("report_types") or [report.report_type]
    return ", ".join(t.replace("_", " ").title() for t in types)


def create_report(
    db: Session,
    workspace_id: uuid.UUID,
    user_id: uuid.UUID,
    payload: ReportCreateRequest,
) -> Report:
    """Creates a new Report configuration in draft status."""
    dataset_ver = payload.dataset_version
    if payload.dataset_id and dataset_ver is None:
        ds = db.query(Dataset).filter(Dataset.id == payload.dataset_id, Dataset.workspace_id == workspace_id).first()
        if ds:
            dataset_ver = ds.active_version

    config_dict = payload.configuration.model_dump() if payload.configuration else {}
    if not config_dict.get("sections"):
        default_sections = _get_default_sections(config_dict.get("report_types") or [payload.report_type])
        config_dict["sections"] = [s.model_dump() for s in default_sections]
    if "include_ai_summary" not in config_dict:
        config_dict["include_ai_summary"] = True
    if "include_ai_insights" not in config_dict:
        config_dict["include_ai_insights"] = True

    report = Report(
        workspace_id=workspace_id,
        created_by_id=user_id,
        dataset_id=payload.dataset_id,
        dataset_version=dataset_ver,
        title=payload.title,
        description=payload.description,
        report_type=payload.report_type,
        output_format=payload.output_format,
        configuration=config_dict,
        status=ReportStatus.DRAFT,
        progress_stage="draft",
        progress_percent=0,
        current_version=1,
        lineage={},
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return report


def get_report(db: Session, workspace_id: uuid.UUID, report_id: uuid.UUID) -> Optional[Report]:
    """Retrieves a single report enforcing strict workspace boundary."""
    return db.query(Report).filter(Report.id == report_id, Report.workspace_id == workspace_id).first()


def list_reports(
    db: Session,
    workspace_id: uuid.UUID,
    report_type: Optional[str] = None,
    status: Optional[str] = None,
    page: int = 1,
    page_size: int = 20,
) -> Tuple[List[Report], int]:
    """Lists workspace reports with filters and pagination."""
    query = db.query(Report).filter(Report.workspace_id == workspace_id)
    if report_type:
        query = query.filter(Report.report_type == report_type)
    if status:
        query = query.filter(Report.status == status)

    total = query.count()
    items = query.order_by(desc(Report.created_at)).offset((page - 1) * page_size).limit(page_size).all()
    return items, total


def update_report(
    db: Session,
    report: Report,
    payload: ReportUpdateRequest,
) -> Report:
    """Updates report title, format, or configuration."""
    if report.status == ReportStatus.RUNNING:
        raise ValueError("Cannot update report configuration while generation is running.")

    if payload.title is not None:
        report.title = payload.title
    if payload.description is not None:
        report.description = payload.description
    if payload.output_format is not None:
        report.output_format = payload.output_format
    if payload.configuration is not None:
        report.configuration = payload.configuration.model_dump()

    db.commit()
    db.refresh(report)
    return report


def delete_report(db: Session, report: Report) -> None:
    """Deletes report, associated versions, and storage artifacts."""
    storage = get_storage_service()
    if report.artifact_location and storage.exists(report.artifact_location):
        try:
            storage.delete(report.artifact_location)
        except Exception:
            pass

    for ver in report.versions:
        if ver.artifact_location and storage.exists(ver.artifact_location):
            try:
                storage.delete(ver.artifact_location)
            except Exception:
                pass

    db.delete(report)
    db.commit()


def queue_report_generation(
    db: Session,
    report: Report,
    output_format: Optional[str] = None,
) -> Report:
    """Transitions report to QUEUED status."""
    if report.status == ReportStatus.RUNNING:
        raise ValueError("Report generation is already running.")

    if output_format:
        report.output_format = output_format

    report.status = ReportStatus.QUEUED
    report.progress_stage = "queued"
    report.progress_percent = 5
    report.error_message = None
    report.started_at = datetime.now(timezone.utc)
    report.completed_at = None

    db.commit()
    db.refresh(report)
    return report


def execute_report_generation_async(report_id: uuid.UUID, db: Optional[Session] = None, bind: Any = None) -> None:
    """
    Background worker task that compiles real analytics and generates the final artifact.
    """
    close_db = False
    if db is None:
        db = Session(bind=bind, expire_on_commit=False, join_transaction_mode="create_savepoint") if bind is not None else SessionLocal()
        close_db = True

    report = None
    try:
        report = db.query(Report).filter(Report.id == report_id).first()
        if not report:
            return

        report.status = ReportStatus.RUNNING
        report.progress_stage = "preparing_data"
        report.progress_percent = 15
        db.commit()

        # Step 1: Collect actual analytical data
        report.progress_stage = "collecting_analytics"
        report.progress_percent = 35
        db.commit()

        cfg = report.configuration or {}
        included_sections = [
            s.get("section_id") for s in cfg.get("sections", []) if s.get("visible", True)
        ]
        data_bundle = collect_report_data(
            db=db,
            workspace_id=report.workspace_id,
            dataset_id=report.dataset_id,
            dataset_version=report.dataset_version,
            included_sections=included_sections,
            include_ai_summary=cfg.get("include_ai_summary", True),
            include_ai_insights=cfg.get("include_ai_insights", True),
            include_charts=cfg.get("include_charts", True),
            summary_type=cfg.get("summary_type", "executive"),
        )

        # Step 2: Render artifact
        report.progress_stage = "rendering_artifact"
        report.progress_percent = 65
        db.commit()

        fmt = report.output_format.lower()
        artifact_bytes: bytes = b""

        if fmt == ReportFormat.XLSX:
            generator = ExcelReportGenerator(title=report.title, report_type=_type_label(report), data=data_bundle)
            artifact_bytes = generator.generate()
            ext = "xlsx"
        elif fmt == ReportFormat.CSV:
            # Fallback for CSV summary
            from app.services.reports.csv_generator import export_anomaly_run_csv, export_dataset_csv, export_forecast_run_csv, export_ml_run_csv
            if data_bundle.wants("anomaly_detection") and data_bundle.anomaly_summary and data_bundle.anomaly_summary.get("run_id"):
                artifact_bytes = export_anomaly_run_csv(db, uuid.UUID(data_bundle.anomaly_summary["run_id"]))
            elif data_bundle.wants("forecasting") and data_bundle.forecast_summary and data_bundle.forecast_summary.get("run_id"):
                artifact_bytes = export_forecast_run_csv(db, uuid.UUID(data_bundle.forecast_summary["run_id"]))
            elif cfg.get("report_types") == [ReportType.MACHINE_LEARNING] and data_bundle.ml_summary:
                artifact_bytes = export_ml_run_csv(db, uuid.UUID(data_bundle.ml_summary["run_id"]))
            elif report.dataset_id:
                artifact_bytes = export_dataset_csv(db, report.workspace_id, report.dataset_id, report.dataset_version or 1)
            else:
                artifact_bytes = b"Lumina Analytics CSV Export\nNo tabular data selected."
            ext = "csv"
        else:
            # Default to PDF
            generator = PDFReportGenerator(title=report.title, report_type=_type_label(report), data=data_bundle)
            artifact_bytes = generator.generate()
            ext = "pdf"

        # Step 3: Persist artifact in storage
        report.progress_stage = "storing_artifact"
        report.progress_percent = 85
        db.commit()

        storage = get_storage_service()
        ver_number = report.current_version
        if report.artifact_location:
            ver_number += 1
            report.current_version = ver_number

        storage_key = f"reports/{report.workspace_id}/{report.id}/v{ver_number}.{ext}"
        size_bytes, sha256_checksum = storage.save_bytes(artifact_bytes, storage_key)

        # Step 4: Record immutable ReportVersion snapshot
        version_record = ReportVersion(
            report_id=report.id,
            workspace_id=report.workspace_id,
            version=ver_number,
            created_by_id=report.created_by_id,
            title=report.title,
            configuration_snapshot=report.configuration,
            artifact_location=storage_key,
            artifact_format=ext,
            file_size_bytes=size_bytes,
            checksum_sha256=sha256_checksum,
            lineage_snapshot=data_bundle.lineage,
            created_at=datetime.now(timezone.utc),
        )
        db.add(version_record)

        # Step 5: Finalize Report state
        report.artifact_location = storage_key
        report.artifact_format = ext
        report.file_size_bytes = size_bytes
        report.checksum_sha256 = sha256_checksum
        report.lineage = data_bundle.lineage
        report.status = ReportStatus.COMPLETED
        report.progress_stage = "completed"
        report.progress_percent = 100
        report.completed_at = datetime.now(timezone.utc)
        db.commit()

        try:
            from app.db.models.notification import NotificationSeverity, NotificationType
            from app.services.notification_service import NotificationService

            NotificationService.create_notification(
                db=db,
                workspace_id=report.workspace_id,
                user_id=report.created_by_id,
                notification_type=NotificationType.REPORT_GENERATED,
                title=f"Report Ready: {report.title}",
                message=f"Generated {ext.upper()} report (v{ver_number}) ready to view or export.",
                severity=NotificationSeverity.SUCCESS,
                link_url="/dashboard/reports",
                send_email=True,
                email_template="report_ready",
                email_context={"title": report.title},
                metadata={"report_id": str(report.id), "version": ver_number},
            )
        except Exception:
            pass

    except Exception as exc:
        logger.error("Report %s failed: %s", report_id, exc, exc_info=True)
        db.rollback()
        if report:
            report.status = ReportStatus.FAILED
            report.progress_stage = "failed"
            report.error_message = public_error(exc)
            report.completed_at = datetime.now(timezone.utc)
            db.commit()
            try:
                from app.db.models.notification import NotificationSeverity, NotificationType
                from app.services.notification_service import NotificationService

                NotificationService.create_notification(
                    db=db,
                    workspace_id=report.workspace_id,
                    user_id=report.created_by_id,
                    notification_type=NotificationType.REPORT_FAILED,
                    title=f"Report Generation Failed: {report.title}",
                    message=f"Report generation failed ({type(exc).__name__}).",
                    severity=NotificationSeverity.ERROR,
                    link_url="/dashboard/reports",
                    send_email=True,
                    email_template="job_failed",
                    email_context={"job_type": "Report Generation", "title": report.title, "message": f"Report failed ({type(exc).__name__})."},
                    metadata={"report_id": str(report.id)},
                )
            except Exception:
                pass
    finally:
        if close_db:
            db.close()


def get_report_preview(db: Session, report: Report) -> ReportPreviewResponse:
    """Builds a rich preview of report sections, metrics, charts, and lineage."""
    cfg = report.configuration or {}
    data = collect_report_data(
        db=db,
        workspace_id=report.workspace_id,
        dataset_id=report.dataset_id,
        dataset_version=report.dataset_version,
        include_ai_summary=cfg.get("include_ai_summary", True),
        include_ai_insights=cfg.get("include_ai_insights", True),
        include_charts=cfg.get("include_charts", True),
        summary_type=cfg.get("summary_type", "executive"),
    )

    preview_sections: List[ReportPreviewSection] = []
    sections = cfg.get("sections", [])
    ds_name = data.dataset_info.get("name") if data.dataset_info else "Workspace Dataset"

    for s in sections:
        sid = s.get("section_id")
        title = s.get("title", sid)
        if not s.get("visible", True):
            continue

        if sid == ReportSectionId.COVER:
            ds_info = data.dataset_info or {}
            preview_sections.append(ReportPreviewSection(
                section_id=sid,
                title=title,
                summary=f"Branded intelligence report for {ds_name} ({(ds_info.get('row_count') or 0):,} rows, {ds_info.get('column_count') or 0} columns).",
                metrics_preview={
                    "dataset": ds_name,
                    "rows": ds_info.get("row_count") or 0,
                    "columns": ds_info.get("column_count") or 0,
                    "completeness": _percent((data.quality or {}).get("completeness_score")),
                },
                chart_available=False,
            ))
        elif sid == ReportSectionId.EXECUTIVE_SUMMARY:
            es = data.executive_summary or {}
            preview_sections.append(ReportPreviewSection(
                section_id=sid,
                title=title,
                summary=es.get("executive_summary", "Evidence-grounded summary prepared from dataset analytics."),
                metrics_preview={"key_findings": es.get("key_findings", [])},
                chart_available=False,
            ))
        elif sid == ReportSectionId.DATASET_OVERVIEW:
            ds_info = data.dataset_info or {}
            preview_sections.append(ReportPreviewSection(
                section_id=sid,
                title=title,
                summary=f"{ds_name} · Format: {str(ds_info.get('file_format', 'parquet')).upper()} · Version v{ds_info.get('version', 1)} · {(ds_info.get('row_count') or 0):,} rows × {ds_info.get('column_count') or len(data.schema_columns)} columns.",
                table_preview=data.schema_columns[:12],
                chart_available=False,
            ))
        elif sid == ReportSectionId.DATA_QUALITY:
            q = data.quality or {}
            preview_sections.append(ReportPreviewSection(
                section_id=sid,
                title=title,
                summary=f"Completeness: {_percent(q.get('completeness_score'))} · Duplicates: {int(q.get('duplicate_count', 0)):,} · Missing Cells: {int(q.get('missing_cells_count', 0)):,}",
                metrics_preview={
                    "completeness_score": q.get("completeness_score"),
                    "validity_score": q.get("validity_score"),
                    "duplicate_count": q.get("duplicate_count", 0),
                    "missing_cells_count": q.get("missing_cells_count", 0),
                    "column_completeness": data.column_completeness[:12],
                },
                chart_available=bool(data.column_completeness),
            ))
        elif sid == ReportSectionId.EDA:
            preview_sections.append(ReportPreviewSection(
                section_id=sid,
                title=title,
                summary=f"Generated {len(data.histograms)} numeric distribution histograms and {len(data.categorical_stats)} categorical breakdowns.",
                metrics_preview={
                    "histograms": data.histograms[:4],
                    "categorical_stats": data.categorical_stats[:2],
                },
                chart_available=bool(data.histograms or data.categorical_stats),
            ))
        elif sid == ReportSectionId.STATISTICAL_ANALYSIS:
            top_pair = (data.correlation_matrix or {}).get("top_pairs", [])
            pair_note = (
                f" Strongest correlation: {top_pair[0]['column_1']} ↔ {top_pair[0]['column_2']} (r = {top_pair[0]['correlation']:.3f})."
                if top_pair
                else ""
            )
            preview_sections.append(ReportPreviewSection(
                section_id=sid,
                title=title,
                summary=f"Descriptive statistics computed for {len(data.numeric_stats)} numeric features.{pair_note}",
                metrics_preview={"correlation_matrix": data.correlation_matrix},
                table_preview=data.numeric_stats[:10],
                chart_available=bool(data.correlation_matrix),
            ))
        elif sid == ReportSectionId.MACHINE_LEARNING:
            preview_sections.append(ReportPreviewSection(
                section_id=sid,
                title=title,
                summary=f"Evaluated models: {data.ml_summary.get('models_evaluated_count', 0) if data.ml_summary else 0}",
                table_preview=data.ml_summary.get("leaderboard", [])[:5] if data.ml_summary else [],
                chart_available=bool(data.ml_summary),
            ))
        elif sid == ReportSectionId.ANOMALY_DETECTION:
            preview_sections.append(ReportPreviewSection(
                section_id=sid,
                title=title,
                summary=f"Detected outliers: {data.anomaly_summary.get('anomaly_count', 0) if data.anomaly_summary else 0}",
                table_preview=data.anomaly_summary.get("top_anomalies", [])[:5] if data.anomaly_summary else [],
                chart_available=bool(data.anomaly_summary),
            ))
        elif sid == ReportSectionId.FORECASTING:
            preview_sections.append(ReportPreviewSection(
                section_id=sid,
                title=title,
                summary=f"Horizon: {data.forecast_summary.get('forecast_horizon', 0) if data.forecast_summary else 0} periods",
                table_preview=data.forecast_summary.get("predictions_sample", [])[:6] if data.forecast_summary else [],
                chart_available=bool(data.forecast_summary),
            ))
        elif sid == ReportSectionId.AI_INSIGHTS:
            preview_sections.append(ReportPreviewSection(
                section_id=sid,
                title=title,
                summary=f"{len(data.ai_insights)} evidence-grounded insight(s) compiled." if data.ai_insights else "Automated analytical patterns & correlations highlighted from dataset metrics.",
                table_preview=data.ai_insights[:4] if data.ai_insights else (data.correlation_matrix or {}).get("top_pairs", [])[:4],
                chart_available=False,
            ))
        elif sid == ReportSectionId.RECOMMENDATIONS:
            recs = (data.executive_summary or {}).get("recommendations", [])
            preview_sections.append(ReportPreviewSection(
                section_id=sid,
                title=title,
                summary=" ".join(recs[:2]) if recs else "No recommendations are available for this dataset.",
                metrics_preview={"recommendations": recs},
                chart_available=False,
            ))
        elif sid == ReportSectionId.METHODOLOGY:
            preview_sections.append(ReportPreviewSection(
                section_id=sid,
                title=title,
                summary=f"Deterministic Lakehouse computation grounded in dataset v{(data.dataset_info or {}).get('version', 1)} with cryptographic checksum lineage.",
                metrics_preview=data.lineage,
                chart_available=False,
            ))
        else:
            preview_sections.append(ReportPreviewSection(
                section_id=sid,
                title=title,
                summary="Analytical section compiled from Lakehouse dataset artifacts.",
                chart_available=False,
            ))

    return ReportPreviewResponse(
        report_id=report.id,
        title=report.title,
        report_type=report.report_type,
        output_format=report.output_format,
        dataset_id=report.dataset_id,
        dataset_name=data.dataset_info.get("name") if data.dataset_info else None,
        sections=preview_sections,
        lineage_sources=data.lineage,
    )
