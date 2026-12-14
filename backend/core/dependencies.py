# @file backend/core/dependencies.py
# @brief FastAPI dependency providers backed by app.state.container

from __future__ import annotations

from fastapi import Depends, Request

from core.container import AppContainer
from core.plugin_manager import PluginManager
from core.settings import Settings
from managers.collector_manager import CollectorManager
from managers.curator_manager import CuratorManager
from managers.exporter_manager import ExporterManager
from managers.reviewer_manager import ReviewerManager
from managers.session_manager import SessionManager


def get_container(request: Request) -> AppContainer:
    container = getattr(request.app.state, "container", None)
    if container is None:
        raise RuntimeError("FastAPI app.state.container is not initialized")
    return container


def get_settings(container: AppContainer = Depends(get_container)) -> Settings:
    return container.settings


def get_plugin_manager(container: AppContainer = Depends(get_container)) -> PluginManager:
    return container.plugins


def get_session_manager(container: AppContainer = Depends(get_container)) -> SessionManager:
    return container.sessions


def get_collector_manager(container: AppContainer = Depends(get_container)) -> CollectorManager:
    return container.collector


def get_curator_manager(container: AppContainer = Depends(get_container)) -> CuratorManager:
    return container.curator


def get_reviewer_manager(container: AppContainer = Depends(get_container)) -> ReviewerManager:
    return container.reviewer


def get_exporter_manager(container: AppContainer = Depends(get_container)) -> ExporterManager:
    return container.exporter
