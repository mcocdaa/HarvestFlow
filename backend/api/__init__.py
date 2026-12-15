# @file backend/api/__init__.py
# @brief Explicit API version router registration

from __future__ import annotations

import logging

from fastapi import Depends, FastAPI

from api.v1 import router as v1_router
from core.auth import require_api_key

logger = logging.getLogger(__name__)

_VERSION_ROUTERS = {
    "v1": v1_router,
}


def register_routers(app: FastAPI, api_version: str = "v1") -> None:
    """Mount the explicitly registered API router for api_version under /api."""
    version_router = _VERSION_ROUTERS.get(api_version)
    if version_router is None:
        raise RuntimeError(f"Unsupported API version: {api_version!r}")

    app.include_router(
        version_router,
        prefix="/api",
        tags=[api_version.upper()],
        dependencies=[Depends(require_api_key)],
    )
    logger.info("[Route] Registered API version: %s", api_version)
