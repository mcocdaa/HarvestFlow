# @file backend/tests/managers_tests/curator_manager/test_evaluate.py
# @brief CuratorManager single-session evaluation and typed SessionScorer tests

from unittest.mock import MagicMock

from core.protocols import PluginRegistry
from managers.curator_manager import CuratorManager


class TestCuratorManagerEvaluate:
    def test_evaluate_session_session_not_found(self):
        sessions = MagicMock()
        sessions.get_session.return_value = None
        manager = CuratorManager(db=MagicMock(), sessions=sessions)

        result = manager.evaluate_session("nonexistent")
        assert result["error"] == "session not found"

    def test_evaluate_session_content_not_found(self):
        sessions = MagicMock()
        sessions.get_session.return_value = {
            "session_id": "test",
            "status": "raw",
            "file_path": "/nonexistent.json",
        }
        manager = CuratorManager(db=MagicMock(), sessions=sessions)

        result = manager.evaluate_session("test")
        assert result["error"] == "content not found"

    def test_evaluate_session_calculates_score_and_respects_default_threshold(self):
        # Single-turn with tool_calls only -> score 4 < default threshold 5 -> NOT auto-approved
        content = {"messages": [{"role": "user", "content": "hi"}], "tool_calls": [{"name": "tool1"}]}
        sessions = MagicMock()
        sessions.get_session.return_value = {
            "session_id": "single-turn",
            "status": "raw",
            "content": content,
        }
        updates_list = []
        sessions.update_session.side_effect = lambda sid, up: updates_list.append(up) or {"session_id": sid, **up}

        manager = CuratorManager(db=MagicMock(), sessions=sessions)
        result = manager.evaluate_session("single-turn")

        assert result["score"] == 4
        assert result["is_high_value"] is False
        assert result["auto_approved"] is False
        assert updates_list[0]["quality_auto_score"] == 4
        sessions.apply_review.assert_not_called()

    def test_evaluate_session_auto_approves_top_score(self):
        content = {
            "messages": [1] * 15,
            "tool_calls": [{"name": "tool1"}],
            "final_output": "result",
        }
        sessions = MagicMock()
        sessions.get_session.return_value = {
            "session_id": "top-score",
            "status": "raw",
            "content": content,
        }
        sessions.update_session.side_effect = lambda sid, up: {"session_id": sid, **up}
        sessions.apply_review.return_value = {"session_id": "top-score", "status": "approved"}

        manager = CuratorManager(db=MagicMock(), sessions=sessions)
        result = manager.evaluate_session("top-score")

        assert result["score"] == 5
        assert result["is_high_value"] is True
        assert result["auto_approved"] is True
        sessions.apply_review.assert_called_once()
        call_args = sessions.apply_review.call_args
        assert call_args.args[1].value == "approved"
        assert call_args.args[2] == "auto_approve"
        assert call_args.kwargs["score"] == 5

    def test_typed_scorer_without_tools_used_falls_back_to_content(self):
        content = {"messages": [1] * 5, "tools_used": ["read_file", "grep"]}
        sessions = MagicMock()
        sessions.get_session.return_value = {
            "session_id": "test",
            "status": "raw",
            "content": content,
        }
        updates_list = []
        sessions.update_session.side_effect = lambda sid, up: updates_list.append(up) or {"session_id": sid, **up}

        class MinimalScorer:
            name = "minimal"

            def score(self, _content):
                return {"score": 2}

        registry = PluginRegistry()
        registry.register_scorer("curators/minimal", MinimalScorer())
        manager = CuratorManager(db=MagicMock(), sessions=sessions, registry=registry)

        result = manager.evaluate_session("test")
        assert updates_list[0]["tools_used"] == ["read_file", "grep"]
        assert result["tools_used"] == ["read_file", "grep"]
        assert result["auto_approved"] is False
