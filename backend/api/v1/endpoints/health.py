import logging

from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from fastapi import APIRouter, HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.api.dependencies import DatabaseSession
from backend.core.config import PROJECT_ROOT, get_settings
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
        config = Config(str(PROJECT_ROOT / "alembic.ini"))
        config.set_main_option("script_location", str(PROJECT_ROOT / "migrations"))
        expected = set(ScriptDirectory.from_config(config).get_heads())
        actual = set(MigrationContext.configure(db.connection()).get_current_heads())
        if actual != expected:
            logger.error("Database migration mismatch: actual=%s expected=%s", actual, expected)
            raise HTTPException(503, "Database migrations required")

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
