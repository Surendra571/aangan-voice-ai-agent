"""FastAPI application entrypoint."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import uuid4

import structlog
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError
from sqlalchemy.exc import TimeoutError as SqlAlchemyTimeoutError

from app.api.v1 import health as health_v1
from app.api.v1.router import api_router
from app.core.config import Settings, get_settings
from app.core.context import get_correlation_id, set_correlation_id
from app.core.exceptions import (
    ConfigurationError,
    ConflictError,
    ExternalIntegrationError,
    ResourceNotFoundError,
)
from app.core.logging import configure_logging, get_logger


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Initialize application resources on startup and clean up on shutdown."""
    settings: Settings = app.state.settings
    logger = get_logger(__name__)
    logger.info(
        "app.startup",
        app_name=settings.app_name,
        environment=settings.app_env,
    )
    yield
    logger.info("app.shutdown", app_name=settings.app_name)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the FastAPI application instance."""
    resolved_settings = settings or get_settings()
    configure_logging(
        log_level=resolved_settings.log_level,
        json_logs=resolved_settings.app_env == "production",
    )

    app = FastAPI(
        title=resolved_settings.app_name,
        version="0.1.0",
        description="AI-powered Loan Against Property (LAP) customer qualification voice agent",
        lifespan=lifespan,
    )
    app.state.settings = resolved_settings

    app.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def correlation_id_middleware(request: Request, call_next):
        correlation_id = request.headers.get("X-Correlation-ID") or str(uuid4())
        set_correlation_id(correlation_id)
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(correlation_id=correlation_id)
        try:
            response = await call_next(request)
        finally:
            set_correlation_id(None)
            structlog.contextvars.clear_contextvars()
        response.headers["X-Correlation-ID"] = correlation_id
        return response

    @app.exception_handler(OperationalError)
    @app.exception_handler(SqlAlchemyTimeoutError)
    async def database_unavailable_handler(
        _request: Request, exc: Exception
    ) -> JSONResponse:
        logger = get_logger(__name__)
        logger.error(
            "database.unavailable_or_timeout",
            error=type(exc).__name__,
            correlation_id=get_correlation_id(),
        )
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "success": False,
                "error": {
                    "code": "DATABASE_UNAVAILABLE",
                    "message": "Database temporarily unavailable.",
                    "correlation_id": get_correlation_id(),
                },
            },
        )

    @app.exception_handler(ResourceNotFoundError)
    async def not_found_handler(
        _request: Request, exc: ResourceNotFoundError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"success": False, "error": {"code": "NOT_FOUND", "message": str(exc)}},
        )

    @app.exception_handler(ConflictError)
    async def conflict_handler(_request: Request, exc: ConflictError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"success": False, "error": {"code": "CONFLICT", "message": str(exc)}},
        )

    @app.exception_handler(ConfigurationError)
    async def config_error_handler(
        _request: Request, exc: ConfigurationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "success": False,
                "error": {"code": "CONFIGURATION_ERROR", "message": str(exc)},
            },
        )

    @app.exception_handler(ExternalIntegrationError)
    async def external_error_handler(
        _request: Request, exc: ExternalIntegrationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_502_BAD_GATEWAY,
            content={
                "success": False,
                "error": {"code": "EXTERNAL_INTEGRATION_ERROR", "message": str(exc)},
            },
        )

    app.include_router(health_v1.router)
    app.include_router(api_router, prefix=resolved_settings.api_v1_prefix)
    return app


app = create_app()
