# @file backend/core/__init__.py
# @brief Core infrastructure exports (no import-time mutable singletons)

from .constants import (
    DEFAULT_AUTO_APPROVE_THRESHOLD,
    DEFAULT_HISTORY_LIMIT,
    DEFAULT_PAGE_SIZE,
    MAX_PAGE_SIZE,
    MAX_SCORE,
    MIN_SCORE,
    ExportFormat,
    SessionStatus,
)
from .database_manager import DatabaseManager
from .plugin_manager import PluginManager
from .protocols import (
    PluginContext,
    PluginRegistry,
    ReviewExtension,
    SessionCollector,
    SessionSanitizer,
    SessionScorer,
)
from .secrets_manager import BaseSecretsClient, LocalSecretsClient, SecretsManager
from .settings import BACKEND_DIR, ROOT_DIR, Settings

__all__ = [
    "BACKEND_DIR",
    "ROOT_DIR",
    "Settings",
    "SessionStatus",
    "ExportFormat",
    "MIN_SCORE",
    "MAX_SCORE",
    "DEFAULT_AUTO_APPROVE_THRESHOLD",
    "MAX_PAGE_SIZE",
    "DEFAULT_PAGE_SIZE",
    "DEFAULT_HISTORY_LIMIT",
    "PluginContext",
    "PluginRegistry",
    "SessionCollector",
    "SessionScorer",
    "SessionSanitizer",
    "ReviewExtension",
    "PluginManager",
    "BaseSecretsClient",
    "LocalSecretsClient",
    "SecretsManager",
    "DatabaseManager",
]
