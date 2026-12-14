# @file backend/api/v1/plugins.py
# @brief Plugins API routes with AppContainer dependency injection

from fastapi import APIRouter, Depends

from api.v1.common import bad_request, not_found, ok
from core.dependencies import get_plugin_manager
from core.plugin_manager import PluginManager

router = APIRouter()


def _set_plugin_enabled(plugins: PluginManager, key: str, enabled: bool) -> dict:
    if key not in plugins.plugins:
        raise not_found("Plugin not found")
    if not plugins.set_enabled(key, enabled):
        raise bad_request("Failed to persist plugin state (plugins.yaml may be read-only)")
    return ok()


@router.get("/plugins")
def get_plugins(
    plugins: PluginManager = Depends(get_plugin_manager),
) -> dict:
    return {"plugins": plugins.get_all()}


@router.get("/plugins/{plugin_type}")
def get_plugins_by_type(
    plugin_type: str,
    plugins: PluginManager = Depends(get_plugin_manager),
) -> dict:
    filtered = [p for p in plugins.get_all() if p.get("plugin_type") == plugin_type]
    return {"plugins": filtered}


@router.post("/plugins/enable")
def enable_plugin(
    key: str,
    plugins: PluginManager = Depends(get_plugin_manager),
) -> dict:
    return _set_plugin_enabled(plugins, key, True)


@router.post("/plugins/disable")
def disable_plugin(
    key: str,
    plugins: PluginManager = Depends(get_plugin_manager),
) -> dict:
    return _set_plugin_enabled(plugins, key, False)
