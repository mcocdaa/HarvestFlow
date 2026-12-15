# @file backend/tests/managers_tests/collector_manager/test_watch_folders.py
# @brief CollectorManager watch folder list operations tests

from unittest.mock import MagicMock

from managers.collector_manager import CollectorManager


class TestCollectorManagerWatchFolders:
    def test_add_watch_folder_adds_new(self, tmp_path):
        manager = CollectorManager(sessions=MagicMock(), data_dir=tmp_path)
        manager.add_watch_folder("/test/path")
        assert "/test/path" in manager.watch_folders

    def test_add_watch_folder_prevents_duplicates(self, tmp_path):
        manager = CollectorManager(sessions=MagicMock(), data_dir=tmp_path)
        manager.add_watch_folder("/test/path")
        manager.add_watch_folder("/test/path")
        assert len(manager.watch_folders) == 1

    def test_remove_watch_folder_removes(self, tmp_path):
        manager = CollectorManager(sessions=MagicMock(), data_dir=tmp_path)
        manager.add_watch_folder("/test/path")
        manager.remove_watch_folder("/test/path")
        assert "/test/path" not in manager.watch_folders

    def test_remove_watch_folder_ignores_not_present(self, tmp_path):
        manager = CollectorManager(sessions=MagicMock(), data_dir=tmp_path)
        manager.remove_watch_folder("/nonexistent")
        assert len(manager.watch_folders) == 0
