"""Health, liveness, readiness, and internal monitoring metrics endpoints."""

import logging
from pathlib import Path
from typing import Any, Dict

from fastapi import APIRouter, Depends, Response, status
from fastapi.responses import JSONResponse, PlainTextResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.metrics import metrics_registry
from app.db.session import get_db
from app.schemas.common import HealthResponse

logger = logging.getLogger("app.api.v1.health")
router = APIRouter(tags=["Health"])


def _check_database(db: Session) -> bool:
    try:
        db.execute(text("SELECT 1"))
        return True
    except Exception as exc:
        logger.error("Database readiness probe failed: %s", type(exc).__name__)
        return False


def _check_storage_writable() -> bool:
    try:
        root = Path(settings.STORAGE_LOCAL_ROOT)
        root.mkdir(parents=True, exist_ok=True)
        probe_file = root / ".healthcheck_probe"
        probe_file.write_text("ok", encoding="utf-8")
        probe_file.unlink(missing_ok=True)
        return True
    except Exception as exc:
        logger.error("Storage readiness probe failed: %s", type(exc).__name__)
        return False


@router.get(
    "/health",
    response_model=HealthResponse,
    status_code=status.HTTP_200_OK,
    summary="Health and readiness probe",
)
def health_check(db: Session = Depends(get_db)):
    db_ok = _check_database(db)
    db_status = "connected" if db_ok else "unhealthy"

    return HealthResponse(
        status="healthy" if db_ok else "degraded",
        database=db_status,
        environment=settings.ENVIRONMENT,
    )


@router.get(
    "/health/live",
    status_code=status.HTTP_200_OK,
    summary="Process liveness probe (no external dependency queries)",
)
def liveness_probe() -> Dict[str, Any]:
    return {
        "status": "alive",
        "app": settings.PROJECT_NAME,
        "environment": settings.ENVIRONMENT,
    }


@router.get(
    "/health/ready",
    summary="Dependency readiness probe checking PostgreSQL and storage writability",
)
def readiness_probe(db: Session = Depends(get_db)):
    db_ok = _check_database(db)
    storage_ok = _check_storage_writable()
    overall_ok = db_ok and storage_ok

    payload = {
        "status": "ready" if overall_ok else "not_ready",
        "checks": {
            "database": "connected" if db_ok else "unavailable",
            "storage": "writable" if storage_ok else "unavailable",
        },
        "environment": settings.ENVIRONMENT,
    }
    return JSONResponse(
        status_code=status.HTTP_200_OK if overall_ok else status.HTTP_503_SERVICE_UNAVAILABLE,
        content=payload,
    )


@router.get(
    "/metrics",
    summary="Operational metrics endpoint (JSON or Prometheus text format)",
)
def get_metrics(format: str = "json") -> Response:
    if not settings.METRICS_ENABLED:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"detail": "Metrics endpoint is disabled."},
        )

    if format.strip().lower() == "prometheus":
        return PlainTextResponse(
            content=metrics_registry.to_prometheus_text(),
            media_type="text/plain; version=0.0.4",
        )

    return JSONResponse(content=metrics_registry.snapshot())
