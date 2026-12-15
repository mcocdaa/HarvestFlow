# @file backend/tests/managers_tests/curator_manager/test_bulk_evaluate.py
# @brief CuratorManager bulk evaluation tests

from unittest.mock import MagicMock

from managers.curator_manager import CuratorManager


class TestCuratorManagerBulkEvaluate:
    def test_evaluate_all_evaluates_all_raw_sessions(self, monkeypatch):
        db = MagicMock()
        db.session_get_by_status.return_value = [
            {"session_id": "1"},
            {"session_id": "2"},
            {"session_id": "3"},
        ]
        manager = CuratorManager(db=db, sessions=MagicMock())
        called = []

        def mock_evaluate(session_id):
            called.append(session_id)
            return {"session_id": session_id, "is_high_value": True}

        monkeypatch.setattr(manager, "evaluate_session", mock_evaluate)
        result = manager.evaluate_all()

        assert result["total"] == 3
        assert result["high_value"] == 3
        assert len(called) == 3

    def test_evaluate_all_counts_low_value(self, monkeypatch):
        db = MagicMock()
        db.session_get_by_status.return_value = [{"session_id": "1"}, {"session_id": "2"}]
        manager = CuratorManager(db=db, sessions=MagicMock())

        outcomes = iter([
            {"session_id": "1", "is_high_value": True},
            {"session_id": "2", "is_high_value": False},
        ])
        monkeypatch.setattr(manager, "evaluate_session", lambda _sid: next(outcomes))

        result = manager.evaluate_all()
        assert result["total"] == 2
        assert result["high_value"] == 1
        assert result["low_value"] == 1

    def test_evaluate_all_filters_error_results(self, monkeypatch):
        db = MagicMock()
        db.session_get_by_status.return_value = [
            {"session_id": "1"},
            {"session_id": "2"},
            {"session_id": "3"},
        ]
        manager = CuratorManager(db=db, sessions=MagicMock())

        outcomes = iter([
            {"session_id": "1", "is_high_value": True},
            {"session_id": "2", "error": "session not found"},
            {"session_id": "3", "is_high_value": False},
        ])
        monkeypatch.setattr(manager, "evaluate_session", lambda _sid: next(outcomes))

        result = manager.evaluate_all()
        assert result["total"] == 3
        assert result["high_value"] == 1
        assert result["low_value"] == 1
