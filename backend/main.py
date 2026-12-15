# @file backend/main.py
# @brief HarvestFlow FastAPI application factory and CLI entrypoint

from __future__ import annotations

import logging
import sys
from contextlib import asynccontextmanager
from typing import List, Optional

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api import register_routers
from core.container import AppContainer
from core.settings import Settings

APP_TITLE = "HarvestFlow"
APP_VERSION = "1.2.0"

logger = logging.getLogger(__name__)


@asynccontextmanager
async def _lifespan(app: FastAPI):
    container: AppContainer = app.state.container
    logger.info("Starting %s v%s", APP_TITLE, APP_VERSION)
    container.startup()
    try:
        yield
    finally:
        logger.info("Shutting down %s", APP_TITLE)
        container.shutdown()


def create_app(
    settings: Optional[Settings] = None,
    *,
    container: Optional[AppContainer] = None,
    load_plugins: bool = True,
) -> FastAPI:
    """Build a self-contained FastAPI application wired to an explicit AppContainer."""
    if container is None:
        cfg = settings if settings is not None else Settings.from_env()
        container = AppContainer.from_settings(cfg, load_plugins=load_plugins)

    app = FastAPI(
        title=APP_TITLE,
        version=APP_VERSION,
        lifespan=_lifespan,
    )
    app.state.container = container

    cors_origins = container.settings.cors_origins
    allow_credentials = "*" not in cors_origins
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=allow_credentials,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_routers(app, api_version=container.settings.api_version)

    for registrar in container.registry.route_registrars:
        registrar(app)

    @app.get("/health")
    async def health_check() -> dict:
        return {"status": "ok"}

    return app


def main(argv: Optional[List[str]] = None) -> None:
    """Parse CLI + environment settings, create the app, and launch uvicorn."""
    settings = Settings.from_cli(argv)
    settings.configure_logging()

    logger.info("Configuration loaded: %s", settings.safe_dump_for_log())
    try:
        app = create_app(settings=settings)
    except Exception as exc:
        logger.error("Application initialization failed: %s", exc, exc_info=True)
        sys.exit(1)

    uvicorn.run(
        app,
        host=settings.host,
        port=settings.port,
        log_level=settings.log_level.lower(),
    )


if __name__ == "__main__":
    main()
