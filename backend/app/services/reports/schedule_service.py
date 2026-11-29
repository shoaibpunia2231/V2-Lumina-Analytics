"""
Phase 10: Scheduled Reporting Automation Engine.

Computes recurring run schedules across global timezones (daily, weekly, monthly)
and triggers automated generation tasks.
"""
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
import zoneinfo
from sqlalchemy.orm import Session
from sqlalchemy import desc

from app.db.models.report import (
    Report,
    ReportSchedule,
    ReportScheduleFrequency,
    ReportStatus,
)
from app.schemas.report import (
    ReportScheduleCreateRequest,
    ReportScheduleUpdateRequest,
)
from app.services.reports.report_service import queue_report_generation


def compute_next_run(
    frequency: str,
    config: Dict[str, Any],
    tz_name: str = "UTC",
    from_time: Optional[datetime] = None,
) -> datetime:
    """
    Calculates the next UTC timestamp for a recurring schedule.
    """
    try:
        tz = zoneinfo.ZoneInfo(tz_name)
    except Exception:
        tz = zoneinfo.ZoneInfo("UTC")

    now_tz = datetime.now(tz) if from_time is None else from_time.astimezone(tz)
    target_hour = int(config.get("hour", 9))
    target_minute = int(config.get("minute", 0))

    if frequency == ReportScheduleFrequency.DAILY:
        candidate = now_tz.replace(hour=target_hour, minute=target_minute, second=0, microsecond=0)
        if candidate <= now_tz:
            candidate += timedelta(days=1)
        return candidate.astimezone(timezone.utc)

    elif frequency == ReportScheduleFrequency.WEEKLY:
        target_dow = int(config.get("day_of_week", 0))  # 0 = Monday, 6 = Sunday
        days_ahead = (target_dow - now_tz.weekday()) % 7
        candidate = now_tz.replace(hour=target_hour, minute=target_minute, second=0, microsecond=0) + timedelta(days=days_ahead)
        if candidate <= now_tz:
            candidate += timedelta(days=7)
        return candidate.astimezone(timezone.utc)

    elif frequency == ReportScheduleFrequency.MONTHLY:
        target_dom = int(config.get("day_of_month", 1))
        # Advance month safely
        year = now_tz.year
        month = now_tz.month
        candidate = None
        for _ in range(12):
            try:
                candidate = now_tz.replace(year=year, month=month, day=target_dom, hour=target_hour, minute=target_minute, second=0, microsecond=0)
                if candidate > now_tz:
                    break
            except ValueError:
                pass
            month += 1
            if month > 12:
                month = 1
                year += 1
        if candidate is None:
            candidate = now_tz + timedelta(days=30)
        return candidate.astimezone(timezone.utc)

    # Default fallback: 24 hours from now
    return (now_tz + timedelta(days=1)).astimezone(timezone.utc)


def create_report_schedule(
    db: Session,
    workspace_id: uuid.UUID,
    report: Report,
    user_id: uuid.UUID,
    payload: ReportScheduleCreateRequest,
) -> ReportSchedule:
    """Creates a new automated schedule for a report."""
    next_run = compute_next_run(
        frequency=payload.frequency,
        config=payload.schedule_configuration,
        tz_name=payload.timezone,
    )

    sched = ReportSchedule(
        workspace_id=workspace_id,
        report_id=report.id,
        created_by_id=user_id,
        frequency=payload.frequency,
        schedule_configuration=payload.schedule_configuration,
        timezone=payload.timezone,
        enabled=payload.enabled,
        output_format=payload.output_format,
        start_at=payload.start_at,
        end_at=payload.end_at,
        next_run_at=next_run,
        last_status="scheduled" if payload.enabled else "disabled",
    )
    db.add(sched)
    db.commit()
    db.refresh(sched)
    return sched


def list_report_schedules(
    db: Session,
    workspace_id: uuid.UUID,
    report_id: Optional[uuid.UUID] = None,
) -> List[ReportSchedule]:
    """Lists schedules for a workspace or specific report."""
    query = db.query(ReportSchedule).filter(ReportSchedule.workspace_id == workspace_id)
    if report_id:
        query = query.filter(ReportSchedule.report_id == report_id)
    return query.order_by(desc(ReportSchedule.created_at)).all()


def update_report_schedule(
    db: Session,
    schedule: ReportSchedule,
    payload: ReportScheduleUpdateRequest,
) -> ReportSchedule:
    """Updates schedule parameters and recomputes next run."""
    if payload.frequency is not None:
        schedule.frequency = payload.frequency
    if payload.schedule_configuration is not None:
        schedule.schedule_configuration = payload.schedule_configuration
    if payload.timezone is not None:
        schedule.timezone = payload.timezone
    if payload.enabled is not None:
        schedule.enabled = payload.enabled
        schedule.last_status = "scheduled" if schedule.enabled else "disabled"
    if payload.output_format is not None:
        schedule.output_format = payload.output_format
    if payload.start_at is not None:
        schedule.start_at = payload.start_at
    if payload.end_at is not None:
        schedule.end_at = payload.end_at

    if schedule.enabled:
        schedule.next_run_at = compute_next_run(
            frequency=schedule.frequency,
            config=schedule.schedule_configuration,
            tz_name=schedule.timezone,
        )
    else:
        schedule.next_run_at = None

    db.commit()
    db.refresh(schedule)
    return schedule


def delete_report_schedule(db: Session, schedule: ReportSchedule) -> None:
    """Deletes an automation schedule."""
    db.delete(schedule)
    db.commit()


def trigger_scheduled_report(db: Session, schedule: ReportSchedule) -> Report:
    """Manually triggers or processes a scheduled report execution."""
    report = db.query(Report).filter(Report.id == schedule.report_id).first()
    if not report:
        raise ValueError("Associated report no longer exists.")

    queue_report_generation(db, report, output_format=schedule.output_format)

    now = datetime.now(timezone.utc)
    schedule.last_run_at = now
    schedule.last_status = "triggered"
    schedule.next_run_at = compute_next_run(
        frequency=schedule.frequency,
        config=schedule.schedule_configuration,
        tz_name=schedule.timezone,
        from_time=now,
    )
    db.commit()
    db.refresh(report)
    return report

