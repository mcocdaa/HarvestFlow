# @file backend/tests/managers_tests/test_reviewer_manager.py
# @brief ReviewerManager tests with explicit dependency injection

from managers.reviewer_manager import ReviewerManager
from managers.session_manager import SessionManager


class TestReviewerManager:
    def test_approve_session_invalid_status(self, db_manager):
        sessions = SessionManager(db=db_manager)
        sessions.create_session({"session_id": "test-session", "status": "raw"})
        reviewer = ReviewerManager(db=db_manager, sessions=sessions)

        result = reviewer.approve_session("test-session")
        assert result["error"] == "invalid status transition"

    def test_reject_session_invalid_status(self, db_manager):
        sessions = SessionManager(db=db_manager)
        sessions.create_session({"session_id": "test-session", "status": "raw"})
        reviewer = ReviewerManager(db=db_manager, sessions=sessions)

        result = reviewer.reject_session("test-session")
        assert result["error"] == "invalid status transition"
