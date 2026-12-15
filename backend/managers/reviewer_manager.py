# @file backend/managers/reviewer_manager.py
# @brief Human review manager with typed ReviewExtension support

from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional

from core.constants import SessionStatus
from core.database_manager import DatabaseManager
from core.protocols import PluginRegistry
from managers.base import BaseManager
from managers.session_manager import SessionManager


class ReviewerManager(BaseManager):
    """Handles human approve/reject flows, batch review, audit log reads, and typed ReviewExtension plugins."""

    def __init__(
        self,
        db: DatabaseManager,
        sessions: SessionManager,
        registry: Optional[PluginRegistry] = None,
    ) -> None:
        super().__init__()
        self._db = db
        self._sessions = sessions
        self._registry = registry

    def _review(
        self,
        session_id: str,
        target_status: SessionStatus,
        action: str,
        notes: Optional[str] = None,
        score: Optional[int] = None,
        extras: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        if self._registry is not None and self._registry.review_extensions:
            session = self._sessions.get_session(session_id)
            for extension in self._registry.review_extensions:
                try:
                    error = extension.validate_review(session, action, extras)
                except Exception as exc:
                    self.logger.error(
                        "ReviewExtension %s validation failed: %s",
                        getattr(extension, "name", extension),
                        exc,
                        exc_info=True,
                    )
                    continue
                if error:
                    return self.error_result(session_id, error)

        if isinstance(extras, dict) and extras.get("chosen"):
            extras = dict(extras)
            orig = extras.get("original_response") or extras.get("rejected")
            if orig:
                extras.setdefault("original_response", orig)
                extras.setdefault("rejected", orig)
            extras.setdefault("diff_applied", True)

        return self._sessions.apply_review(session_id, target_status, action, notes, score, extras)

    def get_extra_fields(self) -> List[Dict[str, Any]]:
        fields: List[Dict[str, Any]] = []
        if self._registry is None:
            return fields
        for extension in self._registry.review_extensions:
            try:
                ext_fields = extension.extra_fields()
                if ext_fields:
                    fields.extend(ext_fields)
            except Exception as exc:
                self.logger.error(
                    "ReviewExtension %s extra_fields failed: %s",
                    getattr(extension, "name", extension),
                    exc,
                    exc_info=True,
                )
        return fields

    def approve_session(
        self,
        session_id: str,
        notes: Optional[str] = None,
        score: Optional[int] = None,
        extras: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        return self._review(session_id, SessionStatus.APPROVED, "approve", notes, score, extras)

    def reject_session(
        self,
        session_id: str,
        notes: Optional[str] = None,
        score: Optional[int] = None,
        extras: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        return self._review(session_id, SessionStatus.REJECTED, "reject", notes, score, extras)

    @staticmethod
    def _batch_operation(
        session_ids: List[str],
        operation_func: Callable[[str], Dict[str, Any]],
    ) -> Dict[str, Any]:
        results = []
        for session_id in session_ids:
            result = operation_func(session_id)
            results.append({
                "session_id": session_id,
                "success": "error" not in result,
            })
        return {
            "total": len(session_ids),
            "success": len([r for r in results if r["success"]]),
            "failed": len([r for r in results if not r["success"]]),
            "results": results,
        }

    def batch_approve(self, session_ids: List[str]) -> Dict[str, Any]:
        return self._batch_operation(session_ids, self.approve_session)

    def batch_reject(self, session_ids: List[str]) -> Dict[str, Any]:
        return self._batch_operation(session_ids, self.reject_session)

    def get_pending_sessions(self, page: int = 1, page_size: int = 20) -> Dict[str, Any]:
        return self._sessions.get_sessions(
            status=SessionStatus.CURATED.value,
            page=page,
            page_size=page_size,
        )

    def get_audit_logs(self, session_id: Optional[str] = None) -> List[Dict[str, Any]]:
        return self._db.audit_log_get(session_id=session_id)
