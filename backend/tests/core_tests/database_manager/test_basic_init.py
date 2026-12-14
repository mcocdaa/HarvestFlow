# @file backend/tests/core_tests/database_manager/test_basic_init.py
# @brief DatabaseManager initialization lifecycle tests

import os

import pytest

from core.database_manager import DatabaseManager


class TestDatabaseManagerBasicInit:
    def setup_method(self):
        self.manager = DatabaseManager()

    def teardown_method(self):
        if self.manager.connection:
            self.manager.close()

    def test_init_creates_tables(self, temp_db_path):
        self.manager.initialize(temp_db_path)

        assert self.manager.connection is not None
        assert os.path.exists(temp_db_path)

    def test_close(self, temp_db_path):
        self.manager.initialize(temp_db_path)
        assert self.manager.connection is not None

        self.manager.close()
        assert self.manager.connection is None

    def test_init_creates_parent_dir(self, tmp_path):
        db_path = tmp_path / "data" / "db" / "test.db"

        self.manager.initialize(db_path)
        assert db_path.exists()
        self.manager.close()

    def test_context_manager_lifecycle(self, tmp_path):
        db_path = tmp_path / "ctx.db"
        with DatabaseManager(db_path) as manager:
            assert manager.connection is not None
            assert db_path.exists()
        assert manager.connection is None

    def test__initialize_tables_raises_when_no_connection(self):
        with pytest.raises(RuntimeError, match="数据库未初始化"):
            self.manager._initialize_tables()

    def test__create_table_raises_when_no_connection(self):
        with pytest.raises(RuntimeError, match="数据库未初始化"):
            self.manager._create_table("CREATE TABLE test (id INTEGER)")
