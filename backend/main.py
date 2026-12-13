import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from backend.api.v1.router import api_router
from backend.core.config import Environment, get_settings
from backend.core.logging import configure_logging

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    configure_logging("backend")

    logger.info("Starting %s backend", app.title)

    try:
        yield
    finally:
        logger.info("Shutting down %s backend", app.title)


def create_app() -> FastAPI:
    settings = get_settings()

    documentation_enabled = settings.environment != Environment.PRODUCTION

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        debug=settings.debug,
        lifespan=lifespan,
        docs_url="/docs" if documentation_enabled else None,
        redoc_url="/redoc" if documentation_enabled else None,
        openapi_url="/openapi.json" if documentation_enabled else None,
    )

    app.include_router(api_router, prefix=settings.api_prefix)

    return app


app = create_app()
