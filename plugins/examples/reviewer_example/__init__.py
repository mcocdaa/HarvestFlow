# @file plugins/examples/reviewer_example/__init__.py
# @brief Example reviewer plugin entrypoint (ReviewExtension protocol)

from core.protocols import PluginContext, PluginRegistry
from plugins.examples.reviewer_example.backend import (
    EXAMPLE_FIELDS,
    ExampleReviewExtension,
    validate_review,
)

__all__ = ["EXAMPLE_FIELDS", "ExampleReviewExtension", "validate_review", "register"]


def register(registry: PluginRegistry, context: PluginContext) -> None:
    registry.register_review_extension(context.plugin_key, ExampleReviewExtension())
