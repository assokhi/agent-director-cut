"""
Creative Director — FastAPI Entrypoint

Main application setup with lifespan management, CORS, and health checks.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan: startup and shutdown hooks."""
    # --- Startup ---
    logger.info("Creative Director starting up...")

    # Load configuration (lazy to avoid import errors during testing)
    from app.config import get_config
    config = get_config()
    app.state.config = config

    logger.info(
        "Config loaded: provider=%s, director=%s, env=%s",
        config.primary_provider,
        config.director_model,
        config.app_env,
    )

    yield

    # --- Shutdown ---
    logger.info("Creative Director shutting down...")


def create_app() -> FastAPI:
    """Application factory — creates and configures the FastAPI app."""
    app = FastAPI(
        title="Agentic Creative Director",
        description="Multimodal AI Storytelling — Text + Images + Audio + Video",
        version="1.0.0",
        lifespan=lifespan,
    )

    # --- CORS ---
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # Tighten in production
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # --- Health Check ---
    @app.get("/health", tags=["system"])
    async def health_check() -> dict[str, str]:
        return {"status": "healthy", "service": "creative-director"}

    # --- Register API routes ---
    from app.api.routes import router
    app.include_router(router)

    # --- Register middleware ---
    from app.api.middleware import setup_middleware
    setup_middleware(app)

    return app


# Module-level app instance for uvicorn
app = create_app()
