# @file plugins/collectors/openclaw/__init__.py
# @brief OpenClaw collector plugin entrypoint (typed SessionCollector registration)

from core.protocols import PluginContext, PluginRegistry
from plugins.collectors.openclaw.backend import OpenClawCollector, build_collector

__all__ = ["OpenClawCollector", "build_collector", "register"]


def register(registry: PluginRegistry, context: PluginContext) -> None:
    collector = build_collector(
        config=context.config,
        agents_dir=context.settings.openclaw_agents_dir,
    )
    registry.register_collector(context.plugin_key, collector)
