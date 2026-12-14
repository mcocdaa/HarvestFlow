# @file plugins/examples/curator_example/__init__.py
# @brief Example curator plugin entrypoint (SessionScorer protocol)

from core.protocols import PluginContext, PluginRegistry
from plugins.examples.curator_example.backend import ExampleCurator

__all__ = ["ExampleCurator", "register"]


def register(registry: PluginRegistry, context: PluginContext) -> None:
    registry.register_scorer(context.plugin_key, ExampleCurator(context.config))
