"""FastAPI application entrypoint for JobTrack."""

import asyncio
import logging
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from app.api.router import api_router
from app.api.routes.health import router as health_router
from app.core.config import settings
from app.core.logging import configure_logging
from app.db.session import engine
from app.services.gmail_scheduler import gmail_sync_loop
from app.services.reminder_scheduler import reminder_check_loop

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Manage application startup and shutdown resources."""
    configure_logging(debug=settings.DEBUG)
    stop_event = asyncio.Event()
    background_tasks: list[asyncio.Task[None]] = []

    if settings.ENVIRONMENT != "test":
        if settings.GMAIL_SYNC_ENABLED:
            background_tasks.append(asyncio.create_task(gmail_sync_loop(stop_event)))
        if settings.REMINDER_CHECK_ENABLED:
            background_tasks.append(asyncio.create_task(reminder_check_loop(stop_event)))

    try:
        yield
    finally:
        stop_event.set()
        for task in background_tasks:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task
        engine.dispose()


def create_app() -> FastAPI:
    """Build and configure the FastAPI application instance."""
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        debug=settings.DEBUG,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=settings.CORS_ALLOW_CREDENTIALS,
        allow_methods=settings.CORS_ALLOW_METHODS,
        allow_headers=settings.CORS_ALLOW_HEADERS,
    )

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next) -> Response:
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Permissions-Policy",
            "camera=(), microphone=(), geolocation=()",
        )
        return response

    @app.exception_handler(SQLAlchemyError)
    async def handle_database_error(_: Request, exc: SQLAlchemyError) -> JSONResponse:
        logger.error("Database error during request: %s", exc.__class__.__name__)
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "detail": "Database connection unavailable. Please verify PostgreSQL is running and DATABASE_URL is configured."
            },
        )

    # Root-level health probes and versioned API endpoints share the same handlers.
    app.include_router(health_router)
    app.include_router(api_router, prefix=settings.API_V1_PREFIX)

    return app


app = create_app()
