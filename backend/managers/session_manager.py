# @file backend/managers/session_manager.py
# @brief Session lifecycle manager with explicit dependency injection

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.constants import MAX_SCORE, MIN_SCORE, SessionStatus
from core.database_manager import DatabaseManager
from core.protocols import PluginRegistry
from managers.base import BaseManager

VALID_STATUS_TRANSITIONS: Dict[SessionStatus, List[SessionStatus]] = {
    SessionStatus.RAW: [SessionStatus.CURATED],
    SessionStatus.CURATED: [SessionStatus.APPROVED, SessionStatus.REJECTED],
    SessionStatus.APPROVED: [SessionStatus.REJECTED],
    SessionStatus.REJECTED: [SessionStatus.APPROVED],
}


class SessionManager(BaseManager):
    """Manages session CRUD, state transitions, sanitization, and atomic review writes."""

    def __init__(
        self,
        db: DatabaseManager,
        data_dir: str | Path = "./data",
        registry: Optional[PluginRegistry] = None,
    ) -> None:
        super().__init__()
        self._db = db
        self._data_dir = Path(data_dir)
        self._registry = registry

    def _sanitize_content(self, content: Any) -> Any:
        if self._registry is None or not isinstance(content, dict):
            return content
        sanitized = content
        for sanitizer in self._registry.sanitizers:
            try:
                result = sanitizer.sanitize(sanitized)
                if isinstance(result, dict):
                    sanitized = result
            except Exception as exc:
                self.logger.error("Sanitizer %s failed: %s", getattr(sanitizer, "name", sanitizer), exc, exc_info=True)
        return sanitized

    def create_session(self, session_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Create a session (idempotent on duplicate session_id) after running sanitizers."""
        session_id = session_data.get("session_id")
        if session_id:
            existing = self._db.session_get(session_id)
            if existing:
                self.logger.debug("Session already exists, skipping: %s", session_id)
                return existing

        payload = dict(session_data)
        if payload.get("content"):
            payload["content"] = self._sanitize_content(payload["content"])
        return self._db.session_create(payload)

    def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        return self._db.session_get(session_id)

    def get_sessions(
        self,
        status: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
        sort: str = "recent",
        cursor: Optional[str] = None,
    ) -> Dict[str, Any]:
        status_val = status.value if isinstance(status, SessionStatus) else status
        return self._db.session_get_all(
            status=status_val,
            page=page,
            page_size=page_size,
            sort=sort,
            cursor=cursor,
        )

    def update_session(
        self,
        session_id: str,
        updates: Dict[str, Any],
        operator: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """Update session fields with state-machine validation and optional audit logging."""
        normalized_updates = dict(updates)
        if isinstance(normalized_updates.get("status"), SessionStatus):
            normalized_updates["status"] = normalized_updates["status"].value

        new_status = normalized_updates.get("status")
        session = None
        if new_status:
            session = self._db.session_get(session_id)
            if not session:
                return None
            current_status = session.get("status", SessionStatus.RAW.value)
            allowed = VALID_STATUS_TRANSITIONS.get(current_status, [])
            if new_status not in allowed:
                self.logger.warning(
                    "Invalid status transition for %s: %r -> %r (allowed: %r)",
                    session_id,
                    current_status,
                    new_status,
                    allowed,
                )
                raise ValueError("invalid status transition")

        result = self._db.session_update(session_id, normalized_updates)
        if result is None and not new_status:
            return session or self._db.session_get(session_id)
        if operator is not None and result is not None:
            self._db.audit_log_create(
                session_id,
                "modify",
                operator,
                json.dumps(normalized_updates, ensure_ascii=False),
            )
        return result

    def apply_review(
        self,
        session_id: str,
        target_status: SessionStatus,
        action: str,
        notes: Optional[str] = None,
        score: Optional[int] = None,
        extras: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Single atomic write path for human and automated approvals/rejections."""
        session = self.get_session(session_id)
        if not session:
            return self.error_result(session_id, "session not found")

        current_status = session.get("status", SessionStatus.RAW.value)
        if target_status.value not in VALID_STATUS_TRANSITIONS.get(current_status, []):
            self.logger.warning(
                "Invalid status transition for %s: %r -> %r",
                session_id,
                current_status,
                target_status.value,
            )
            return self.error_result(session_id, "invalid status transition")

        if score is not None and (not isinstance(score, int) or isinstance(score, bool) or not (MIN_SCORE <= score <= MAX_SCORE)):
            return self.error_result(session_id, f"score must be an integer between {MIN_SCORE} and {MAX_SCORE}")

        manual_score = score if score is not None else session.get("quality_manual_score", 0)
        return self._db.session_review_apply(
            session_id,
            target_status.value,
            manual_score,
            action,
            notes,
            extras,
        )

    def delete_session(self, session_id: str) -> bool:
        """Delete session DB record and safely remove its file only if contained within data_dir."""
        session = self._db.session_get(session_id)
        if not session:
            return False

        if not self._db.session_delete(session_id):
            return False

        file_path = session.get("file_path")
        if file_path and os.path.exists(file_path):
            try:
                data_dir = self._data_dir.resolve()
                resolved_file = Path(file_path).resolve()
                if resolved_file.is_relative_to(data_dir) and resolved_file != data_dir:
                    os.remove(resolved_file)
                else:
                    self.logger.warning(
                        "Skipping deletion of file outside DATA_DIR: %s (DATA_DIR=%s)",
                        file_path,
                        data_dir,
                    )
            except Exception as exc:
                self.logger.warning("Failed to delete session file %s: %s", file_path, exc, exc_info=True)

        return True

    def get_session_content(self, session_id: str) -> Optional[Dict[str, Any]]:
        session = self.get_session(session_id)
        if not session:
            self.logger.warning("Session not found: %s", session_id)
            return None

        if session.get("content"):
            return session["content"]

        self.logger.warning("No content in database for session: %s", session_id)
        return None

    def get_stats(self) -> Dict[str, Any]:
        return self._db.stats_get()
