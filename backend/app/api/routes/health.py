"""Health-check endpoints for liveness and PostgreSQL readiness."""

import logging

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import check_database_connection, get_db
from app.schemas.health import DatabaseHealthStatus, HealthStatus

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("", response_model=HealthStatus, summary="API liveness check")
def health_check() -> HealthStatus:
    """Confirm the API service process is running."""
    return HealthStatus(
        status="ok",
        service=settings.APP_NAME,
        version=settings.APP_VERSION,
        environment=settings.ENVIRONMENT,
    )


@router.get(
    "/db",
    response_model=DatabaseHealthStatus,
    summary="PostgreSQL readiness check",
)
def database_health_check(
    response: Response,
    db: Session = Depends(get_db),
) -> DatabaseHealthStatus:
    """Verify PostgreSQL connectivity via a lightweight SELECT 1 query."""
    try:
        check_database_connection(db)
        return DatabaseHealthStatus(
            status="ok",
            service=settings.APP_NAME,
            version=settings.APP_VERSION,
            environment=settings.ENVIRONMENT,
            database="connected",
        )
    except SQLAlchemyError as exc:
        logger.warning("Database health check failed: %s", exc)
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return DatabaseHealthStatus(
            status="degraded",
            service=settings.APP_NAME,
            version=settings.APP_VERSION,
            environment=settings.ENVIRONMENT,
            database="disconnected",
        )

