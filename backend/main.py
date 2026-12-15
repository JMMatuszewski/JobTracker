import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from backend.api.v1.router import api_router
from backend.core.config import Environment, get_settings
from backend.core.logging import configure_logging
from shared.validation import FIELDS, RULES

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
        debug=False,
        lifespan=lifespan,
        docs_url="/docs" if documentation_enabled else None,
        redoc_url="/redoc" if documentation_enabled else None,
        openapi_url="/openapi.json" if documentation_enabled else None,
    )

    @app.middleware("http")
    async def internal_api(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        if request.method not in {"GET", "HEAD", "OPTIONS"} and (
            "origin" in request.headers
            or "sec-fetch-site" in request.headers
            or request.headers.get("x-jobtracker") != "api"
        ):
            return JSONResponse({"detail": "Browser requests must use the frontend"}, 403)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(RequestValidationError)
    async def invalid_input(request: Request, exc: RequestValidationError) -> JSONResponse:
        errors = []
        for item in exc.errors():
            rule = item["msg"].removeprefix("Value error, ")
            errors.append(
                {
                    "type": item["type"],
                    "loc": [key for key in item["loc"] if isinstance(key, int) or key in FIELDS],
                    "msg": rule if rule in RULES else "Invalid value",
                }
            )
        return JSONResponse({"detail": errors}, 422)

    app.include_router(api_router, prefix=settings.api_prefix)

    return app


app = create_app()
