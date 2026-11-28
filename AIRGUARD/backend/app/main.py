"""
AIRGUARD — Urban Air Quality Intelligence Platform
FastAPI Application Entry Point
"""
from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager
from typing import AsyncGenerator

import structlog
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.core.logging import configure_logging
from app.database.session import engine, create_db_tables
from app.api.v1.router import api_router
from app.core.exceptions import AirGuardException
from app.scheduler import start_scheduler, shutdown_scheduler

configure_logging()
logger = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan: startup and shutdown."""
    logger.info(
        "AIRGUARD starting",
        environment=settings.ENVIRONMENT,
        version="1.0.0",
    )
    # Initialize DB tables (Alembic handles migrations in production)
    try:
        await create_db_tables()
        logger.info("Database connection verified")
    except Exception as exc:
        logger.error("Database connection failed", error=str(exc))
        raise

    # Start background monitoring scheduler
    try:
        start_scheduler()
    except Exception as exc:
        logger.error("Failed to start monitoring scheduler", error=str(exc))

    yield

    # Shutdown background monitoring scheduler
    try:
        shutdown_scheduler()
    except Exception as exc:
        logger.warning("Error stopping scheduler", error=str(exc))

    logger.info("AIRGUARD shutting down")


def create_application() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title="AIRGUARD API",
        description="Urban Air Quality Intelligence Platform — Backend API",
        version="1.0.0",
        docs_url="/api/docs" if settings.ENVIRONMENT != "production" else None,
        redoc_url="/api/redoc" if settings.ENVIRONMENT != "production" else None,
        openapi_url="/api/openapi.json" if settings.ENVIRONMENT != "production" else None,
        lifespan=lifespan,
    )

    # CORS
    allowed_origins = [
        str(o).rstrip("/")
        for o in settings.ALLOWED_ORIGINS
        if o
    ]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins if allowed_origins else ["*"],
        allow_origin_regex=r"https://.*\.onrender\.com|http://localhost:\d+",
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["*"],
    )

    # Routers
    app.include_router(api_router, prefix="/api/v1")

    # Root endpoint
    @app.get("/", tags=["System"])
    async def root() -> dict:
        return {
            "name": "AIRGUARD API",
            "version": "1.0.0",
            "status": "online",
            "health": "/health",
            "docs": "/api/docs",
        }

    # Health endpoints
    @app.get("/health", tags=["System"])
    async def health_check() -> dict:
        return {"status": "healthy", "service": "airguard-api"}

    @app.get("/ready", tags=["System"])
    async def readiness_check() -> dict:
        return {"status": "ready", "environment": settings.ENVIRONMENT}

    # Global exception handler
    @app.exception_handler(AirGuardException)
    async def airguard_exception_handler(
        request: Request, exc: AirGuardException
    ) -> JSONResponse:
        logger.warning(
            "Application exception",
            path=request.url.path,
            status_code=exc.status_code,
            detail=exc.detail,
        )
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": exc.detail, "code": exc.code},
        )

    @app.exception_handler(Exception)
    async def generic_exception_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        logger.error(
            "Unhandled exception",
            path=request.url.path,
            error=str(exc),
            exc_info=True,
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": "An internal error occurred", "code": "INTERNAL_ERROR"},
        )

    return app


app = create_application()
create_app = create_application
