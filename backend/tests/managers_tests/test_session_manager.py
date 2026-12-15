# @file backend/tests/managers_tests/test_session_manager.py
# @brief SessionManager lifecycle, state transition, and file cleanup tests

from unittest.mock import MagicMock

import pytest

from core.constants import SessionStatus
from managers.session_manager import VALID_STATUS_TRANSITIONS, SessionManager


class TestSessionManager:
    def test_update_session_invalid_transition_raises(self):
        mock_db = MagicMock()
        mock_db.session_get.return_value = {"session_id": "test", "status": "raw"}
        manager = SessionManager(db=mock_db)

        with pytest.raises(ValueError, match="invalid status transition"):
            manager.update_session("test", {"status": "approved"})


class TestApplyReview:
    def test_apply_review_success_curated_to_approved(self, db_manager):
        sm = SessionManager(db=db_manager)
        sm.create_session({"session_id": "rev-1"})
        sm.update_session("rev-1", {"status": SessionStatus.CURATED.value})

        result = sm.apply_review("rev-1", SessionStatus.APPROVED, "approve", notes="ok", score=4)
        assert "error" not in result
        assert result["status"] == SessionStatus.APPROVED.value
        assert result["quality_manual_score"] == 4

    def test_apply_review_missing_session(self, db_manager):
        sm = SessionManager(db=db_manager)
        result = sm.apply_review("no-such-id", SessionStatus.APPROVED, "approve")
        assert result == {"session_id": "no-such-id", "error": "session not found"}

    def test_apply_review_invalid_transition(self, db_manager):
        sm = SessionManager(db=db_manager)
        sm.create_session({"session_id": "rev-2"})
        result = sm.apply_review("rev-2", SessionStatus.APPROVED, "approve")
        assert result == {"session_id": "rev-2", "error": "invalid status transition"}

    def test_apply_review_rejects_out_of_range_score(self, db_manager):
        sm = SessionManager(db=db_manager)
        sm.create_session({"session_id": "rev-range"})
        sm.update_session("rev-range", {"status": SessionStatus.CURATED.value})

        for bad_score in (0, 6, 90, -1):
            res = sm.apply_review("rev-range", SessionStatus.APPROVED, "approve", score=bad_score)
            assert "error" in res

    def test_apply_review_score_falls_back_to_existing(self, db_manager):
        sm = SessionManager(db=db_manager)
        sm.create_session({"session_id": "rev-3"})
        sm.update_session("rev-3", {
            "status": SessionStatus.CURATED.value,
            "quality_manual_score": 3,
        })

        result = sm.apply_review("rev-3", SessionStatus.REJECTED, "reject")
        assert "error" not in result
        assert result["quality_manual_score"] == 3


class TestValidStatusTransitionsShape:
    def test_shape_preserved(self):
        assert {
            s.value: [x.value for x in v]
            for s, v in VALID_STATUS_TRANSITIONS.items()
        } == {
            "raw": ["curated"],
            "curated": ["approved", "rejected"],
            "approved": ["rejected"],
            "rejected": ["approved"],
        }


class TestDeleteSessionFileCleanup:
    def test_delete_removes_db_record_and_file(self, db_manager, tmp_path):
        sm = SessionManager(db=db_manager, data_dir=tmp_path)
        session_file = tmp_path / "session.json"
        session_file.write_text("{}", encoding="utf-8")

        created = sm.create_session({
            "session_id": "sess-del-1",
            "file_path": str(session_file),
        })
        assert created is not None

        assert sm.delete_session("sess-del-1") is True
        assert db_manager.session_get("sess-del-1") is None
        assert not session_file.exists()

    def test_delete_blocks_file_outside_data_dir(self, db_manager, tmp_path):
        data_dir = tmp_path / "data"
        data_dir.mkdir()
        outside_file = tmp_path / "outside.json"
        outside_file.write_text("{}", encoding="utf-8")

        sm = SessionManager(db=db_manager, data_dir=data_dir)
        sm.create_session({
            "session_id": "sess-outside",
            "file_path": str(outside_file),
        })

        assert sm.delete_session("sess-outside") is True
        assert db_manager.session_get("sess-outside") is None
        assert outside_file.exists()

    def test_delete_missing_file_returns_true(self, db_manager, tmp_path):
        sm = SessionManager(db=db_manager, data_dir=tmp_path)
        sm.create_session({
            "session_id": "sess-del-2",
            "file_path": "/nonexistent/path/session.json",
        })
        assert sm.delete_session("sess-del-2") is True

    def test_delete_unknown_session_returns_false(self, db_manager):
        sm = SessionManager(db=db_manager)
        assert sm.delete_session("no-such-id") is False
