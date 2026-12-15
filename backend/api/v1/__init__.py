# @file backend/api/v1/__init__.py
# @brief Explicit API v1 router assembly (no silent dynamic scanning)

from fastapi import APIRouter

from api.v1 import collector, curator, exporter, plugins, reviewer, session

router = APIRouter(prefix="/v1")
router.include_router(collector.router, tags=["collector"])
router.include_router(curator.router, tags=["curator"])
router.include_router(exporter.router, tags=["exporter"])
router.include_router(plugins.router, tags=["plugins"])
router.include_router(reviewer.router, tags=["reviewer"])
router.include_router(session.router, tags=["session"])
