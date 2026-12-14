# @file backend/core/container.py
# @brief Explicit application dependency container owning all service lifecycles

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Optional

from core.database_manager import DatabaseManager
from core.plugin_manager import PluginManager
from core.protocols import PluginRegistry
from core.secrets_manager import SecretsManager
from core.settings import Settings
from managers.collector_manager import CollectorManager
from managers.curator_manager import CuratorManager
from managers.exporter_manager import ExporterManager
from managers.reviewer_manager import ReviewerManager
from managers.session_manager import SessionManager

logger = logging.getLogger(__name__)


@dataclass
class AppContainer:
    """Self-contained runtime container replacing module-level mutable singletons.

    Each container owns an isolated Settings, PluginRegistry, PluginManager,
    SecretsManager, DatabaseManager, and business manager graph.
    """

    settings: Settings
    registry: PluginRegistry
    plugins: PluginManager
    secrets: SecretsManager
    db: DatabaseManager
    sessions: SessionManager
    collector: CollectorManager
    curator: CuratorManager
    reviewer: ReviewerManager
    exporter: ExporterManager

    @classmethod
    def from_settings(
        cls,
        settings: Optional[Settings] = None,
        *,
        load_plugins: bool = True,
    ) -> "AppContainer":
        """Build and initialize an isolated AppContainer from typed Settings."""
        cfg = settings or Settings()
        registry = PluginRegistry()

        plugins = PluginManager(
            plugins_dir=cfg.resolved_plugins_dir,
            registry=registry,
            settings=cfg,
        )
        plugins.discover()
        if load_plugins:
            plugins.load_enabled()

        secrets = SecretsManager(settings=cfg, registry=registry)
        if not secrets.initialize(plugins.get_plugin_secrets()):
            raise RuntimeError("SecretsManager initialization failed")

        db = DatabaseManager(db_path=cfg.db_path)
        db.initialize()

        sessions = SessionManager(db=db, data_dir=cfg.data_dir, registry=registry)
        collector = CollectorManager(
            sessions=sessions,
            registry=registry,
            data_dir=cfg.data_dir,
            watch_folders=cfg.watch_folders,
            watch_enabled=cfg.watch_enabled,
            watch_interval=cfg.watch_interval_seconds,
        )
        curator = CuratorManager(
            db=db,
            sessions=sessions,
            registry=registry,
            enabled=cfg.curator_enabled,
            auto_approve_threshold=cfg.auto_approve_threshold,
        )
        reviewer = ReviewerManager(db=db, sessions=sessions, registry=registry)
        exporter = ExporterManager(
            db=db,
            default_format=cfg.export_default_format,
            output_dir=cfg.resolved_export_output_dir,
        )

        return cls(
            settings=cfg,
            registry=registry,
            plugins=plugins,
            secrets=secrets,
            db=db,
            sessions=sessions,
            collector=collector,
            curator=curator,
            reviewer=reviewer,
            exporter=exporter,
        )

    def startup(self) -> None:
        """Start runtime background workers (e.g., directory watcher if enabled)."""
        if self.collector.watch_enabled:
            self.collector.start_watching()

    def shutdown(self) -> None:
        """Stop background workers and release database connections cleanly."""
        self.collector.stop_watching()
        self.db.close()

    def __enter__(self) -> "AppContainer":
        self.startup()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.shutdown()
