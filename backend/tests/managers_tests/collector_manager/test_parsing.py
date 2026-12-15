# @file backend/tests/managers_tests/collector_manager/test_parsing.py
# @brief CollectorManager file parsing tests

import json
from unittest.mock import MagicMock

from managers.collector_manager import CollectorManager


class TestCollectorManagerParsing:
    def test_parse_session_file_success_with_session_id(self, tmp_path):
        manager = CollectorManager(sessions=MagicMock(), data_dir=tmp_path)
        file_path = tmp_path / "test.json"
        file_path.write_text(json.dumps({"session_id": "my-session-id", "messages": []}), encoding="utf-8")

        result = manager.parse_session_file(str(file_path))
        assert result is not None
        assert result["session_id"] == "my-session-id"

    def test_parse_session_file_generates_session_id(self, tmp_path):
        manager = CollectorManager(sessions=MagicMock(), data_dir=tmp_path)
        file_path = tmp_path / "test.json"
        file_path.write_text(json.dumps({"messages": []}), encoding="utf-8")

        result = manager.parse_session_file(str(file_path))
        assert result is not None
        assert result["session_id"].startswith("session_")

    def test_parse_session_file_invalid_json_returns_none(self, tmp_path):
        manager = CollectorManager(sessions=MagicMock(), data_dir=tmp_path)
        file_path = tmp_path / "bad.json"
        file_path.write_text("bad json {{", encoding="utf-8")

        assert manager.parse_session_file(str(file_path)) is None
