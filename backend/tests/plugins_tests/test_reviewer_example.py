# @file backend/tests/plugins_tests/test_reviewer_example.py
# @brief Example reviewer plugin tests (typed ReviewExtension protocol)

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[3]
for p in (str(PROJECT_ROOT), str(PROJECT_ROOT / "backend")):
    if p not in sys.path:
        sys.path.insert(0, p)

from core.protocols import PluginContext, PluginRegistry  # noqa: E402
from core.settings import Settings  # noqa: E402
from managers.reviewer_manager import ReviewerManager  # noqa: E402
from managers.session_manager import SessionManager  # noqa: E402
from plugins.reviewers.example import register as register_reviewer_example  # noqa: E402
from plugins.reviewers.example.backend import validate_review  # noqa: E402


def test_example_plugin_registers_review_extension(db_manager, tmp_path):
    registry = PluginRegistry()
    context = PluginContext(
        plugin_key="reviewers/example",
        settings=Settings(data_dir=tmp_path, db_path=tmp_path / "test.db"),
        manifest={},
        config={},
        plugin_path=PROJECT_ROOT / "plugins" / "reviewers" / "example",
    )
    register_reviewer_example(registry, context)

    sessions = SessionManager(db=db_manager, data_dir=tmp_path, registry=registry)
    reviewer = ReviewerManager(db=db_manager, sessions=sessions, registry=registry)

    fields = reviewer.get_extra_fields()
    assert [f["name"] for f in fields] == ["data_quality", "use_case", "needs_review"]
    assert fields[0]["type"] == "select"


def test_validate_review_skips_non_approve_actions():
    assert validate_review({"session_id": "any-session", "content": {"messages": []}}, "reject", {}) is None


def test_validate_review_blocks_short_session_and_poor_quality():
    short_session = {"session_id": "s1", "content": {"messages": [{"role": "user", "content": "hi"}]}}
    assert validate_review(short_session, "approve", {}) is not None

    valid_session = {
        "session_id": "s2",
        "content": {
            "messages": [
                {"role": "user", "content": "hi"},
                {"role": "assistant", "content": "hello"},
            ]
        },
    }
    assert validate_review(valid_session, "approve", {"data_quality": "较差"}) is not None
    assert validate_review(valid_session, "approve", {"data_quality": "优秀"}) is None
