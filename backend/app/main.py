from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.api.v1.health import liveness_probe, readiness_probe
from app.api.v1.router import api_router
from app.core.config import settings
from app.core.csrf import CSRFMiddleware
from app.core.exceptions import register_exception_handlers
from app.core.logging import logger
from app.core.middleware import (
    RateLimitMiddleware,
    RequestIDMiddleware,
    SecurityHeadersMiddleware,
)
from app.db.session import engine


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup configuration validation, DB verification, and shutdown cleanup."""
    settings.validate_runtime_config()
    settings.validate_production_config()
    if settings.is_production and settings.EMAIL_PROVIDER == "mock":
        logger.warning("EMAIL_PROVIDER=mock: password reset and notification emails will not be delivered.")
    logger.info("Initializing %s in %s mode...", settings.PROJECT_NAME, settings.ENVIRONMENT)
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        logger.info("PostgreSQL database connection verified successfully.")
    except Exception as exc:
        logger.error("Failed to connect to PostgreSQL database on startup: %s", type(exc).__name__)
        raise exc

    yield

    logger.info("Shutting down %s gracefully...", settings.PROJECT_NAME)
    engine.dispose()
    logger.info("Database connection pools closed.")


app = FastAPI(
    title=settings.PROJECT_NAME,
    version="1.0.0",
    docs_url="/api/docs" if settings.DEBUG else None,
    redoc_url="/api/redoc" if settings.DEBUG else None,
    openapi_url="/api/openapi.json" if settings.DEBUG else None,
    lifespan=lifespan,
)

# Register centralized safe exception handlers (preserves `detail` + adds `code`, `message`, `request_id`)
register_exception_handlers(app)

# Middleware stack (Starlette executes LIFO: last registered executes outermost/first)
app.add_middleware(CSRFMiddleware)
app.add_middleware(RateLimitMiddleware)
app.add_middleware(SecurityHeadersMiddleware)

# Explicit CORS configuration (wildcards rejected in Settings). Private-network origins are
# trusted only outside production; production accepts CORS_ORIGINS and nothing else.
_DEV_ORIGIN_REGEX = (
    r"^https?://(localhost|127\.0\.0\.1|192\.168\.\d{1,3}\.\d{1,3}|10\.\d{1,3}\.\d{1,3}\.\d{1,3})(:\d+)?$"
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_origin_regex=None if settings.is_production else _DEV_ORIGIN_REGEX,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-CSRF-Token", "X-Request-ID", "Authorization"],
    expose_headers=[
        "set-cookie",
        "X-Request-ID",
        "X-Process-Time-Ms",
        "Retry-After",
        "X-RateLimit-Limit",
        "X-RateLimit-Remaining",
    ],
)

# Outermost middleware: assigns/validates X-Request-ID & records HTTP latency/count metrics
app.add_middleware(RequestIDMiddleware)

# Include API routes under version prefix
app.include_router(api_router, prefix=settings.API_V1_STR)


# Top-level health probe aliases for container orchestrators and load balancers
@app.get("/health", tags=["Health"])
def root_health():
    return {"status": "ok", "app": settings.PROJECT_NAME}


@app.get("/health/live", tags=["Health"])
def root_health_live():
    return liveness_probe()


@app.get("/health/ready", tags=["Health"])
def root_health_ready(db: Session = Depends(get_db)):
    return readiness_probe(db=db)
