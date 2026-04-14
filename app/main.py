"""
Application entry point.

Creates the FastAPI app, registers routers, and exposes a health-check
endpoint used by Docker and load-balancer liveness probes.
"""

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.rate_routes import router as rate_router
from app.api.routes import router as affordability_router
from app.core.config import settings

logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )

    # ── CORS ─────────────────────────────────────────────────────────────────
    # Tighten allowed_origins in production to your actual frontend domain(s)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Routers ──────────────────────────────────────────────────────────────
    app.include_router(affordability_router)
    app.include_router(rate_router)

    # ── Health check ─────────────────────────────────────────────────────────
    @app.get("/health", tags=["Health"], summary="Liveness probe")
    def health() -> dict:
        return {"status": "ok", "version": settings.app_version}

    logger.info("App '%s' v%s initialised.", settings.app_name, settings.app_version)
    return app


app = create_app()
