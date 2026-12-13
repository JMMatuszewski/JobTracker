import logging

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.api.dependencies import DatabaseSession
from backend.core.config import get_settings
from shared.schemas import HealthResponse, ReadinessResponse

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    settings = get_settings()

    return HealthResponse(
        status="ok",
        application=settings.app_name,
        version=settings.app_version,
        environment=settings.environment.value,
    )


@router.get("/ready", response_model=ReadinessResponse)
def readiness_check(
    db: DatabaseSession,
) -> ReadinessResponse:
    try:
        db.execute(text("SELECT 1")).scalar_one()

    except SQLAlchemyError as exc:
        logger.exception("Database readiness check failed")

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database unavailable",
        ) from exc

    return ReadinessResponse(
        status="ready",
        database="ok",
    )
