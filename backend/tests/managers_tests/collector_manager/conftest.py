# @file backend/tests/managers_tests/collector_manager/conftest.py
# @brief CollectorManager test fixtures

import pytest

from core.database_manager import DatabaseManager
from managers.collector_manager import CollectorManager
from managers.session_manager import SessionManager


@pytest.fixture
def collector_mgr(tmp_path):
    db = DatabaseManager(tmp_path / "collector.db")
    db.initialize()
    sessions = SessionManager(db=db, data_dir=tmp_path)
    mgr = CollectorManager(sessions=sessions, data_dir=tmp_path)
    yield mgr
    mgr.stop_watching()
    db.close()
