# @file plugins/examples/collector_example/__init__.py
# @brief Example collector plugin entrypoint (SessionCollector protocol)

from core.protocols import PluginContext, PluginRegistry
from plugins.examples.collector_example.backend import ExampleCollector

__all__ = ["ExampleCollector", "register"]


def register(registry: PluginRegistry, context: PluginContext) -> None:
    registry.register_collector(context.plugin_key, ExampleCollector(context.config))
