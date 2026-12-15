# @file backend/tests/managers_tests/collector_manager/test_import_helpers.py
# @brief CollectorManager import helper tests

from unittest.mock import MagicMock

from managers.collector_manager import CollectorManager


class TestBuildSessionRecord:
    def test_build_session_record_attaches_file_path(self):
        session_data = {"session_id": "test-session", "messages": []}
        record = CollectorManager._build_session_record("/path/to/file.json", session_data)
        assert record["file_path"] == "/path/to/file.json"

    def test_build_session_record_content_is_original_snapshot(self):
        session_data = {"session_id": "test-session", "messages": []}
        record = CollectorManager._build_session_record("/path/to/file.json", session_data)
        assert record["content"] == {"session_id": "test-session", "messages": []}
        assert "file_path" not in record["content"]

    def test_build_session_record_does_not_mutate_input(self):
        session_data = {"session_id": "test-session", "messages": []}
        original = dict(session_data)
        CollectorManager._build_session_record("/path/to/file.json", session_data)
        assert session_data == original


class TestCreateSession:
    def test_create_session_returns_session_id(self, tmp_path):
        sessions = MagicMock()
        sessions.create_session.side_effect = lambda d: d
        manager = CollectorManager(sessions=sessions, data_dir=tmp_path)
        assert manager._create_session({"session_id": "test-session", "messages": []}) == "test-session"

    def test_create_session_returns_none_when_create_raises(self, tmp_path):
        sessions = MagicMock()
        sessions.create_session.side_effect = RuntimeError("Database connection failed")
        manager = CollectorManager(sessions=sessions, data_dir=tmp_path)
        assert manager._create_session({"session_id": "test-session", "messages": []}) is None
