# @file backend/tests/conftest.py
# @brief Shared pytest fixtures for isolated Settings, DatabaseManager, and AppContainer instances

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from core.container import AppContainer  # noqa: E402
from core.database_manager import DatabaseManager  # noqa: E402
from core.settings import Settings  # noqa: E402


@pytest.fixture
def temp_db_path(tmp_path):
    return str(tmp_path / "test.db")


@pytest.fixture
def test_settings(tmp_path):
    plugins_dir = tmp_path / "plugins"
    plugins_dir.mkdir(exist_ok=True)
    return Settings(
        host="127.0.0.1",
        port=3000,
        data_dir=tmp_path / "data",
        db_path=tmp_path / "test.db",
        plugins_dir=plugins_dir,
        log_level="DEBUG",
        cors_origins=["*"],
        secrets_yaml=None,
        secrets_cache_ttl=300,
    )


@pytest.fixture
def db_manager(temp_db_path):
    manager = DatabaseManager(db_path=temp_db_path)
    manager.initialize()
    yield manager
    manager.close()


@pytest.fixture
def container(test_settings):
    app_container = AppContainer.from_settings(test_settings, load_plugins=False)
    yield app_container
    app_container.shutdown()


@pytest.fixture
def temp_plugins_dir(tmp_path):
    yield tmp_path


@pytest.fixture
def plugin_yaml_content():
    return """
name: "Test Plugin"
type: "collector"
version: "1.0.0"
description: "Test plugin for unit testing"
secrets:
  - name: "TEST_API_KEY"
    description: "Test API Key"
    level: "optional"
    default: "test-key-123"
backend_entry: "main.py"
"""
