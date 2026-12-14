# @file backend/tests/managers_tests/collector_manager/test_import.py
# @brief CollectorManager import tests

import json
from unittest.mock import MagicMock

from managers.collector_manager import CollectorManager


class TestCollectorManagerImport:
    def test_import_session_success(self, tmp_path):
        sessions = MagicMock()
        sessions.create_session.side_effect = lambda d: d
        manager = CollectorManager(sessions=sessions, data_dir=tmp_path)

        source_file = tmp_path / "test.json"
        source_file.write_text(json.dumps({"session_id": "test-import", "messages": []}), encoding="utf-8")

        result = manager.import_session(str(source_file))
        assert result == "test-import"

    def test_import_session_parse_fails_returns_none(self, tmp_path):
        manager = CollectorManager(sessions=MagicMock(), data_dir=tmp_path)
        source_file = tmp_path / "bad.json"
        source_file.write_text("bad", encoding="utf-8")
        assert manager.import_session(str(source_file)) is None

    def test_import_all_returns_correct_counts(self, tmp_path):
        sessions = MagicMock()
        sessions.get_session.return_value = None
        sessions.create_session.side_effect = lambda d: d
        manager = CollectorManager(sessions=sessions, data_dir=tmp_path)

        source_dir = tmp_path / "source"
        source_dir.mkdir()
        for i in range(3):
            (source_dir / f"{i}.json").write_text(
                json.dumps({"session_id": f"test-{i}", "messages": []}),
                encoding="utf-8",
            )

        result = manager.import_all(str(source_dir))
        assert result["total"] == 3
        assert result["imported"] == 3
        assert result["failed"] == 0
        assert result["skipped"] == 0

    def test_import_all_mixed_success_and_failure(self, tmp_path):
        sessions = MagicMock()
        sessions.get_session.return_value = None
        sessions.create_session.side_effect = lambda d: d
        manager = CollectorManager(sessions=sessions, data_dir=tmp_path)

        source_dir = tmp_path / "source"
        source_dir.mkdir()
        for i in range(2):
            (source_dir / f"{i}.json").write_text(
                json.dumps({"session_id": f"test-{i}", "messages": []}),
                encoding="utf-8",
            )
        (source_dir / "bad.json").write_text("bad json", encoding="utf-8")

        result = manager.import_all(str(source_dir))
        assert result["total"] == 3
        assert result["imported"] == 2
        assert result["failed"] == 1
        assert result["skipped"] == 0

    def test_import_all_no_files_returns_zero(self, tmp_path):
        manager = CollectorManager(sessions=MagicMock(), data_dir=tmp_path)
        source_dir = tmp_path / "empty"
        source_dir.mkdir()

        result = manager.import_all(str(source_dir))
        assert result["total"] == 0
        assert result["imported"] == 0
        assert result["failed"] == 0
        assert result["skipped"] == 0

    def test_import_all_includes_session_ids_and_failed_files(self, tmp_path):
        sessions = MagicMock()
        sessions.get_session.return_value = None
        sessions.create_session.side_effect = lambda d: d
        manager = CollectorManager(sessions=sessions, data_dir=tmp_path)

        source_dir = tmp_path / "source"
        source_dir.mkdir()
        for i in range(2):
            (source_dir / f"{i}.json").write_text(json.dumps({"session_id": f"test-{i}"}), encoding="utf-8")
        (source_dir / "bad.json").write_text("bad json", encoding="utf-8")

        result = manager.import_all(str(source_dir))
        assert len(result["session_ids"]) == 2
        assert len(result["failed_files"]) == 1
        assert "bad.json" in result["failed_files"][0]
        assert result["skipped_ids"] == []

    def test_import_session_returns_none_when_create_fails(self, tmp_path):
        sessions = MagicMock()
        sessions.create_session.side_effect = RuntimeError("Database connection failed")
        manager = CollectorManager(sessions=sessions, data_dir=tmp_path)

        source_file = tmp_path / "test.json"
        source_file.write_text('{"session_id": "test-fail", "messages": []}', encoding="utf-8")

        assert manager.import_session(str(source_file)) is None
