# @file plugins/examples/service_example/__init__.py
# @brief Example service plugin entrypoint

from core.protocols import PluginContext, PluginRegistry
from plugins.examples.service_example.backend import ExampleService

__all__ = ["ExampleService", "register"]


def register(registry: PluginRegistry, context: PluginContext) -> None:
    service = ExampleService(config=context.config)
    registry.register_routes(context.plugin_key, service.register_routes)
