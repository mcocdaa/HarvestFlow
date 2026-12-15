# @file backend/tests/managers_tests/collector_manager/test_init.py
# @brief CollectorManager constructor and Settings watch-folder wiring tests

from unittest.mock import MagicMock

from core.settings import Settings
from managers.collector_manager import CollectorManager


class TestCollectorManagerInit:
    def test_init_parses_watch_folders(self, tmp_path):
        settings = Settings(watch_folders="/folder1, /folder2,/folder3", data_dir=tmp_path)
        manager = CollectorManager(
            sessions=MagicMock(),
            data_dir=settings.data_dir,
            watch_folders=settings.watch_folders,
        )
        assert manager.watch_folders == ["/folder1", "/folder2", "/folder3"]

    def test_init_empty_watch_folders(self, tmp_path):
        settings = Settings(watch_folders="", data_dir=tmp_path)
        manager = CollectorManager(
            sessions=MagicMock(),
            data_dir=settings.data_dir,
            watch_folders=settings.watch_folders,
        )
        assert manager.watch_folders == []

    def test_init_skips_empty_folders_in_split(self, tmp_path):
        settings = Settings(watch_folders=" /folder1,, /folder2 ,", data_dir=tmp_path)
        manager = CollectorManager(
            sessions=MagicMock(),
            data_dir=settings.data_dir,
            watch_folders=settings.watch_folders,
        )
        assert manager.watch_folders == ["/folder1", "/folder2"]
