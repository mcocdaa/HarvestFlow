# @file backend/tests/managers_tests/collector_manager/test_scanning.py
# @brief CollectorManager folder scanning tests

from unittest.mock import MagicMock

from managers.collector_manager import CollectorManager


class TestCollectorManagerScanning:
    def test_scan_folder_returns_json_files(self, tmp_path):
        manager = CollectorManager(sessions=MagicMock(), data_dir=tmp_path)
        (tmp_path / "file1.json").write_text("{}", encoding="utf-8")
        (tmp_path / "file2.json").write_text("{}", encoding="utf-8")
        (tmp_path / "file.txt").write_text("text", encoding="utf-8")

        result = manager.scan_folder(str(tmp_path))
        assert len(result) == 2
        assert any("file1.json" in f for f in result)
        assert any("file2.json" in f for f in result)

    def test_scan_folder_recursive(self, tmp_path):
        manager = CollectorManager(sessions=MagicMock(), data_dir=tmp_path)
        subdir = tmp_path / "subdir"
        subdir.mkdir()
        (subdir / "file.json").write_text("{}", encoding="utf-8")

        result = manager.scan_folder(str(tmp_path))
        assert len(result) == 1
        assert "subdir" in result[0]

    def test_scan_folder_none_when_no_folder_provided(self, tmp_path):
        manager = CollectorManager(sessions=MagicMock(), data_dir=tmp_path)
        assert manager.scan_folder(None) == []

    def test_scan_folder_folder_not_exists(self, tmp_path):
        manager = CollectorManager(sessions=MagicMock(), data_dir=tmp_path)
        assert manager.scan_folder("/nonexistent/path") == []

    def test_scan_folder_uses_first_watch_folder(self, tmp_path):
        inbox = tmp_path / "inbox"
        inbox.mkdir()
        (inbox / "a.json").write_text("{}", encoding="utf-8")
        manager = CollectorManager(sessions=MagicMock(), data_dir=tmp_path, watch_folders=[str(inbox)])
        result = manager.scan_folder(None)
        assert len(result) == 1
