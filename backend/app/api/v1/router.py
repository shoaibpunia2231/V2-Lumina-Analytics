from fastapi import APIRouter
from app.api.v1.auth import router as auth_router
from app.api.v1.health import router as health_router
from app.api.v1.workspaces import router as workspaces_router
from app.api.v1.invitations import (
    workspace_invitations_router,
    invitations_router,
)
from app.api.v1.datasets import router as datasets_router
from app.api.v1.jobs import router as jobs_router
from app.api.v1.workflow import router as workflow_router
from app.api.v1.analysis import router as analysis_router
from app.api.v1.etl import router as etl_router
from app.api.v1.statistics import router as statistics_router
from app.api.v1.ml import router as ml_router
from app.api.v1.anomaly import router as anomaly_router
from app.api.v1.forecasting import router as forecasting_router
from app.api.v1.ai import router as ai_router
from app.api.v1.reports import router as reports_router
from app.api.v1.billing import router as billing_router
from app.api.v1.notifications import router as notifications_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(auth_router)
api_router.include_router(workspaces_router)
api_router.include_router(workspace_invitations_router)
api_router.include_router(invitations_router)
api_router.include_router(datasets_router)
api_router.include_router(workflow_router)
api_router.include_router(jobs_router)
api_router.include_router(analysis_router)
api_router.include_router(etl_router)
api_router.include_router(statistics_router)
api_router.include_router(ml_router)
api_router.include_router(anomaly_router)
api_router.include_router(forecasting_router)
api_router.include_router(ai_router)
api_router.include_router(reports_router)
api_router.include_router(billing_router)
api_router.include_router(notifications_router)

