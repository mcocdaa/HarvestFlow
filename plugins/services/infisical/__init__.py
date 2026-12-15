# @file plugins/services/infisical/__init__.py
# @brief Infisical secrets service plugin entrypoint

from typing import Optional

from core.protocols import PluginContext, PluginRegistry
from core.secrets_manager import BaseSecretsClient
from core.settings import Settings
from plugins.services.infisical.backend import InfisicalSDKClient

__all__ = ["InfisicalSDKClient", "register"]


def _build_client(settings: Settings) -> Optional[BaseSecretsClient]:
    if InfisicalSDKClient.is_configured(settings):
        return InfisicalSDKClient()
    return None


def register(registry: PluginRegistry, context: PluginContext) -> None:
    registry.register_secrets_client(context.plugin_key, _build_client)
