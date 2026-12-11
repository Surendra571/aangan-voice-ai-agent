"""Health and readiness endpoints."""

from fastapi import APIRouter
from sqlalchemy.exc import SQLAlchemyError

from app.api.deps import SettingsDep
from app.core.logging import get_logger
from app.database.session import check_database_connection
from app.schemas.health import HealthResponse

router = APIRouter(tags=["health"])
logger = get_logger(__name__)


@router.get("/health", response_model=HealthResponse, summary="Liveness check")
def health_check(settings: SettingsDep) -> HealthResponse:
    """Return basic service liveness without requiring external dependencies."""
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        environment=settings.app_env,
        database="not_checked",
    )


@router.get("/ready", response_model=HealthResponse, summary="Readiness check")
def readiness_check(settings: SettingsDep) -> HealthResponse:
    """Verify service readiness including PostgreSQL connectivity."""
    try:
        check_database_connection()
        db_status = "connected"
        overall_status = "ok"
    except SQLAlchemyError as exc:
        logger.warning("readiness.database_unavailable", error=str(exc))
        db_status = "unavailable"
        overall_status = "degraded"

    return HealthResponse(
        status=overall_status,
        service=settings.app_name,
        environment=settings.app_env,
        database=db_status,
    )
