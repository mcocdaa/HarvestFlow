# @file plugins/curators/pii_cleaner/__init__.py
# @brief PII redaction plugin entrypoint (typed SessionSanitizer registration)

from core.protocols import PluginContext, PluginRegistry
from plugins.curators.pii_cleaner.backend import (
    PIISanitizer,
    clean_session_content,
    clean_text,
)

__all__ = ["PIISanitizer", "clean_text", "clean_session_content", "register"]


def register(registry: PluginRegistry, context: PluginContext) -> None:
    registry.register_sanitizer(context.plugin_key, PIISanitizer())
