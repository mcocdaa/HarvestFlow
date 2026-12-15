# @file backend/tests/managers_tests/curator_manager/test_extraction.py
# @brief CuratorManager tag and tool extraction tests

from unittest.mock import MagicMock

from managers.curator_manager import CuratorManager


class TestCuratorManagerExtraction:
    def setup_method(self):
        self.manager = CuratorManager(db=MagicMock(), sessions=MagicMock())

    def test_extract_tags_from_task_type_and_role(self):
        content = {"task_type": "debugging", "agent_role": "coder"}
        tags = self.manager._extract_tags(content)
        assert tags == ["debugging", "coder"]

    def test_extract_tags_from_tool_calls(self):
        content = {
            "task_type": "coding",
            "tool_calls": [{"name": "python"}, {"name": "bash"}],
        }
        tags = self.manager._extract_tags(content)
        assert tags == ["coding", "python", "bash"]

    def test_extract_tags_removes_duplicates(self):
        content = {"task_type": "python", "tool_calls": [{"name": "python"}]}
        assert self.manager._extract_tags(content) == ["python"]

    def test_extract_tools_from_both_sources(self):
        content = {
            "tools_used": ["tool1", "tool2"],
            "tool_calls": [{"name": "tool2"}, {"name": "tool3"}],
        }
        assert set(self.manager._extract_tools(content)) == {"tool1", "tool2", "tool3"}

    def test_extract_tools_removes_duplicates(self):
        content = {"tools_used": ["tool1", "tool1"], "tool_calls": [{"name": "tool1"}]}
        assert self.manager._extract_tools(content) == ["tool1"]

    def test_extract_tool_names_skips_non_dict_and_missing_name(self):
        content = {
            "tool_calls": [
                "not a dict",
                {"missing_name": "test"},
                {"name": "valid_tool"},
                None,
            ]
        }
        assert self.manager._extract_tool_names_from_calls(content) == ["valid_tool"]
