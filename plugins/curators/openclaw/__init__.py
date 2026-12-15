# @file plugins/curators/openclaw/__init__.py
# @brief OpenClaw curator plugin entrypoint (typed SessionScorer registration)

from core.protocols import PluginContext, PluginRegistry
from plugins.curators.openclaw.backend import OpenClawCurator

__all__ = ["OpenClawCurator", "register"]


def register(registry: PluginRegistry, context: PluginContext) -> None:
    registry.register_scorer(context.plugin_key, OpenClawCurator(context.config))
