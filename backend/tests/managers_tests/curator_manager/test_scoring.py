# @file backend/tests/managers_tests/curator_manager/test_scoring.py
# @brief CuratorManager builtin scoring tests

from unittest.mock import MagicMock

from managers.curator_manager import CuratorManager


class TestCuratorManagerScoring:
    def setup_method(self):
        self.manager = CuratorManager(db=MagicMock(), sessions=MagicMock())

    def test_calculate_score_base_score(self):
        assert self.manager._calculate_score({}) == 3

    def test_calculate_score_adds_for_many_messages(self):
        assert self.manager._calculate_score({"messages": [1] * 15}) == 4

    def test_calculate_score_adds_for_over_20_messages(self):
        assert self.manager._calculate_score({"messages": [1] * 25}) == 5

    def test_calculate_score_adds_for_tool_calls(self):
        assert self.manager._calculate_score({"tool_calls": [{"name": "test"}]}) == 4

    def test_calculate_score_adds_for_tools_used(self):
        assert self.manager._calculate_score({"tools_used": ["test"]}) == 4

    def test_calculate_score_adds_for_final_output(self):
        assert self.manager._calculate_score({"final_output": "result"}) == 4

    def test_calculate_score_adds_for_result(self):
        assert self.manager._calculate_score({"result": "result"}) == 4

    def test_calculate_score_max_at_5(self):
        content = {
            "messages": [1] * 20,
            "tool_calls": [],
            "final_output": "result",
        }
        assert self.manager._calculate_score(content) == 5
