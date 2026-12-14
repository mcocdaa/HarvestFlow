# @file backend/tests/plugins_tests/test_openclaw_curator.py
# @brief OpenClaw SessionScorer protocol, list-content handling, and threshold tests

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[3]
for p in [str(PROJECT_ROOT), str(PROJECT_ROOT / "backend")]:
    if p not in sys.path:
        sys.path.insert(0, p)

from core.protocols import PluginContext, PluginRegistry  # noqa: E402
from core.settings import Settings  # noqa: E402
from managers.curator_manager import CuratorManager  # noqa: E402
from managers.session_manager import SessionManager  # noqa: E402
from plugins.curators.openclaw import OpenClawCurator, register as register_openclaw_curator  # noqa: E402


@pytest.fixture
def curator_env(db_manager, tmp_path):
    registry = PluginRegistry()
    context = PluginContext(
        plugin_key="curators/openclaw",
        settings=Settings(data_dir=tmp_path / "data", db_path=tmp_path / "test.db"),
        manifest={},
        config={},
        plugin_path=PROJECT_ROOT / "plugins" / "curators" / "openclaw",
    )
    register_openclaw_curator(registry, context)
    sessions = SessionManager(db=db_manager, data_dir=tmp_path, registry=registry)
    curator = CuratorManager(db=db_manager, sessions=sessions, registry=registry)
    return db_manager, sessions, curator, registry


def make_raw_session(sessions, session_id="oc-1", **content_extra):
    content = {
        "session_id": session_id,
        "agent_id": "backend_dev",
        "messages": [
            {"role": "user", "content": "fix the bug"},
            {
                "role": "assistant",
                "content": "I will fix it",
                "tool_calls": [{"type": "tool_use", "name": "read_file"}],
            },
            {
                "role": "assistant",
                "content": "```python\nprint(1)\n```",
                "tool_calls": [{"type": "tool_use", "name": "write_file"}],
            },
            {
                "role": "assistant",
                "content": "fixed",
                "tool_calls": [{"type": "tool_use", "name": "run_tests"}],
            },
        ],
        "tools_used": ["read_file", "write_file", "run_tests"],
        "has_tool_calls": True,
        "message_count": 20,
        **content_extra,
    }
    return sessions.create_session({
        "session_id": session_id,
        "file_path": f"/tmp/{session_id}.jsonl",
        "content": content,
        "status": "raw",
    })


def make_low_value_session(sessions, session_id="oc-low"):
    content = {
        "session_id": session_id,
        "agent_id": "backend_dev",
        "messages": [
            {"role": "user", "content": "hello"},
            {"role": "assistant", "content": "hi there"},
        ],
        "tools_used": [],
        "has_tool_calls": False,
        "message_count": 2,
    }
    return sessions.create_session({
        "session_id": session_id,
        "file_path": f"/tmp/{session_id}.jsonl",
        "content": content,
        "status": "raw",
    })


class TestOpenClawCuratorScorer:
    def test_low_value_stays_curated(self, curator_env):
        db, sessions, curator, _registry = curator_env
        make_low_value_session(sessions, "oc-1")

        result = curator.evaluate_session("oc-1")
        assert result["session_id"] == "oc-1"
        assert result["score"] == 2
        assert "score_reasons" in result
        assert result["auto_approved"] is False
        stored = db.session_get("oc-1")
        assert stored["status"] == "curated"
        assert stored["quality_auto_score"] == 2

    def test_score_4_stays_curated_under_default_threshold_5(self, curator_env):
        db, sessions, curator, _registry = curator_env
        make_raw_session(sessions, "oc-mid", message_count=20)

        result = curator.evaluate_session("oc-mid")
        # 2 base + 1 tool_call_success + 1 decision_chain + 1 explicit_output = 5
        # Remove decision chain to score 4 and confirm it does NOT auto-approve at default threshold=5
        assert result["score"] == 5

        make_raw_session(
            sessions,
            "oc-4",
            messages=[
                {"role": "user", "content": "fix"},
                {
                    "role": "assistant",
                    "content": "```python\nprint(1)\n```",
                    "tool_calls": [{"type": "tool_use", "name": "read_file"}],
                },
            ],
            message_count=2,
        )
        res4 = curator.evaluate_session("oc-4")
        assert res4["score"] == 4
        assert res4["is_high_value"] is False
        assert res4["auto_approved"] is False
        assert db.session_get("oc-4")["status"] == "curated"

    def test_top_score_5_auto_approves(self, curator_env):
        db, sessions, curator, _registry = curator_env
        make_raw_session(sessions, "oc-hi", message_count=25)

        result = curator.evaluate_session("oc-hi")
        assert result["score"] == 5
        assert result["auto_approved"] is True
        assert db.session_get("oc-hi")["status"] == "approved"

    def test_not_raw_returns_error(self, curator_env):
        db, sessions, curator, _registry = curator_env
        make_raw_session(sessions, "oc-2")
        db.session_update("oc-2", {"status": "curated"})
        assert curator.evaluate_session("oc-2") == {
            "session_id": "oc-2",
            "error": "session is not in raw status",
        }

    def test_missing_session_returns_error(self, curator_env):
        _db, _sessions, curator, _registry = curator_env
        assert curator.evaluate_session("no-such") == {
            "session_id": "no-such",
            "error": "session not found",
        }

    def test_disabled_returns_error(self, curator_env):
        _db, sessions, curator, _registry = curator_env
        make_raw_session(sessions, "oc-3")
        curator.enabled = False
        assert curator.evaluate_session("oc-3") == {
            "session_id": "oc-3",
            "error": "curator disabled",
        }

    def test_exception_falls_back_to_builtin(self, curator_env, monkeypatch):
        db, sessions, curator, registry = curator_env
        make_raw_session(sessions, "oc-fb", message_count=4)
        curator.auto_approve_threshold = 5

        def boom(_content):
            raise RuntimeError("boom")

        monkeypatch.setattr(registry.scorers[0], "score", boom)
        result = curator.evaluate_session("oc-fb")

        assert "score_reasons" not in result
        assert result["score"] == 4
        assert result["auto_approved"] is False
        assert db.session_get("oc-fb")["status"] == "curated"

    def test_list_typed_message_content_does_not_crash_and_detects_output(self):
        curator = OpenClawCurator()
        session = {
            "has_tool_calls": True,
            "message_count": 4,
            "messages": [
                {"role": "user", "content": [{"type": "text", "text": "Fix a bug in app.py"}]},
                {
                    "role": "assistant",
                    "content": [
                        {"type": "text", "text": "Here is the patch:\n```python\ndef handle_error():\n    return True\n```"},
                        {"type": "tool_use", "name": "write_file"},
                    ],
                },
                {
                    "role": "user",
                    "content": [
                        {"type": "tool_result", "content": "def handle_error(): return True"},
                    ],
                },
            ],
            "tools_used": ["write_file"],
        }

        result = curator.score(session)
        assert result["score"] == 4
        assert "明确的最终输出" in result["score_reasons"]
        assert "工具调用成功" in result["score_reasons"]
        assert "bug-fix" in result["tags"]

    def test_check_tool_call_success_distinguishes_errors_from_benign_code(self):
        curator = OpenClawCurator()

        session_same_msg = {
            "has_tool_calls": True,
            "messages": [
                {
                    "role": "assistant",
                    "content": "running tool",
                    "tool_calls": [
                        {"type": "tool_use", "name": "bash"},
                        {"type": "tool_result", "content": "Command failed with Error: exit 1"},
                    ],
                }
            ],
        }
        assert curator._check_tool_call_success(session_same_msg) is False

        session_cross_msg = {
            "has_tool_calls": True,
            "messages": [
                {
                    "role": "assistant",
                    "content": "calling read_file",
                    "tool_calls": [{"type": "tool_use", "name": "read_file"}],
                },
                {
                    "role": "user",
                    "content": "[tool_result]",
                    "tool_calls": [{"type": "tool_result", "is_error": True, "content": "File not found"}],
                },
            ],
        }
        assert curator._check_tool_call_success(session_cross_msg) is False

        session_code_with_error_word = {
            "has_tool_calls": True,
            "messages": [
                {
                    "role": "assistant",
                    "content": "reading handler",
                    "tool_calls": [{"type": "tool_use", "name": "read_file"}],
                },
                {
                    "role": "user",
                    "content": "[tool_result]",
                    "tool_calls": [{"type": "tool_result", "content": "def handle_error(err):\n    return ok"}],
                },
            ],
        }
        assert curator._check_tool_call_success(session_code_with_error_word) is True
