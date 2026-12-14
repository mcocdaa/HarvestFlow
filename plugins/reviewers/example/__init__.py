# @file plugins/reviewers/example/__init__.py
# @brief Example reviewer plugin entrypoint (typed ReviewExtension registration)

from core.protocols import PluginContext, PluginRegistry
from plugins.reviewers.example.backend import (
    EXAMPLE_FIELDS,
    ExampleReviewExtension,
    validate_review,
)

__all__ = ["EXAMPLE_FIELDS", "ExampleReviewExtension", "validate_review", "register"]


def register(registry: PluginRegistry, context: PluginContext) -> None:
    registry.register_review_extension(context.plugin_key, ExampleReviewExtension())
