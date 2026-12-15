# @file backend/managers/curator_manager.py
# @brief Automated session curation manager using typed SessionScorer plugins

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from core.constants import (
    DEFAULT_AUTO_APPROVE_THRESHOLD,
    MAX_SCORE,
    MIN_SCORE,
    SessionStatus,
)
from core.database_manager import DatabaseManager
from core.protocols import PluginRegistry
from managers.base import BaseManager
from managers.session_manager import SessionManager

DEFAULT_BASE_SCORE = 3
MESSAGE_COUNT_THRESHOLD_1 = 10
MESSAGE_COUNT_THRESHOLD_2 = 20


class CuratorManager(BaseManager):
    """Evaluates raw sessions on a 1-5 scale and transitions them to curated (or auto-approved)."""

    def __init__(
        self,
        db: DatabaseManager,
        sessions: SessionManager,
        registry: Optional[PluginRegistry] = None,
        enabled: bool = True,
        auto_approve_threshold: int = DEFAULT_AUTO_APPROVE_THRESHOLD,
    ) -> None:
        super().__init__()
        self._db = db
        self._sessions = sessions
        self._registry = registry
        self.enabled: bool = bool(enabled)
        self._auto_approve_threshold: int = DEFAULT_AUTO_APPROVE_THRESHOLD
        self.auto_approve_threshold = auto_approve_threshold

    @property
    def auto_approve_threshold(self) -> int:
        return self._auto_approve_threshold

    @auto_approve_threshold.setter
    def auto_approve_threshold(self, value: int) -> None:
        if isinstance(value, bool) or not isinstance(value, int) or not (MIN_SCORE <= value <= MAX_SCORE):
            raise ValueError(
                f"auto_approve_threshold must be an integer between {MIN_SCORE} and {MAX_SCORE}, got {value!r}"
            )
        self._auto_approve_threshold = value

    def evaluate_session(self, session_id: str) -> Dict[str, Any]:
        """Validate, score via registered SessionScorer or builtin scorer, persist curated state, and optionally auto-approve."""
        if not self.enabled:
            return self.error_result(session_id, "curator disabled")

        content, error = self._validate_for_evaluation(session_id)
        if error or content is None:
            return self.error_result(session_id, error or "content not found")

        scored = self._score(content)
        score = max(MIN_SCORE, min(MAX_SCORE, int(scored["score"])))
        # Auto-approval is strictly governed by CuratorManager.auto_approve_threshold (1-5).
        is_high_value = score >= self.auto_approve_threshold
        tags = scored.get("tags", [])
        tools_used = scored.get("tools_used", content.get("tools_used", []))

        self._sessions.update_session(
            session_id,
            {
                "quality_auto_score": score,
                "tags": tags,
                "tools_used": tools_used,
                "status": SessionStatus.CURATED.value,
            },
        )

        auto_approved = False
        if is_high_value:
            review_result = self._sessions.apply_review(
                session_id,
                SessionStatus.APPROVED,
                "auto_approve",
                notes=f"score {score} >= threshold {self.auto_approve_threshold}",
                score=score,
            )
            auto_approved = "error" not in review_result

        result: Dict[str, Any] = {
            "session_id": session_id,
            "score": score,
            "is_high_value": is_high_value,
            "tags": tags,
            "tools_used": tools_used,
            "auto_approved": auto_approved,
        }
        result.update({k: v for k, v in scored.items() if k not in result})
        return result

    def _validate_for_evaluation(self, session_id: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        session = self._sessions.get_session(session_id)
        if not session:
            return None, "session not found"

        if session.get("status") != SessionStatus.RAW.value:
            return None, "session is not in raw status"

        content = session.get("content")
        if not content:
            return None, "content not found"

        return content, None

    def _score(self, content: Dict[str, Any]) -> Dict[str, Any]:
        """Run the first registered SessionScorer plugin that returns a valid result, else fall back to builtin scoring."""
        if self._registry is not None:
            for scorer in self._registry.scorers:
                try:
                    plugin_result = scorer.score(content)
                    if isinstance(plugin_result, dict) and "score" in plugin_result:
                        return plugin_result
                except Exception as exc:
                    self.logger.error(
                        "Scorer plugin %s failed; falling back: %s",
                        getattr(scorer, "name", scorer),
                        exc,
                        exc_info=True,
                    )

        score = self._calculate_score(content)
        tool_names = self._extract_tool_names_from_calls(content)
        return {
            "score": score,
            "tags": self._extract_tags(content, tool_names),
            "tools_used": self._extract_tools(content, tool_names),
        }

    def _calculate_score(self, content: Dict[str, Any]) -> int:
        score = DEFAULT_BASE_SCORE

        if content.get("messages"):
            message_count = len(content.get("messages", []))
            if message_count > MESSAGE_COUNT_THRESHOLD_1:
                score += 1
            if message_count > MESSAGE_COUNT_THRESHOLD_2:
                score += 1

        if content.get("tool_calls") or content.get("tools_used"):
            score += 1

        if content.get("final_output") or content.get("result"):
            score += 1

        return max(MIN_SCORE, min(score, MAX_SCORE))

    @staticmethod
    def _extract_tool_names_from_calls(content: Dict[str, Any]) -> List[str]:
        tool_names: List[str] = []
        if content.get("tool_calls"):
            for tool_call in content.get("tool_calls", []):
                if isinstance(tool_call, dict) and tool_call.get("name"):
                    tool_names.append(tool_call["name"])
        return tool_names

    @staticmethod
    def _unique_names(names: List[str]) -> List[str]:
        seen = set()
        result: List[str] = []
        for name in names:
            if name not in seen:
                seen.add(name)
                result.append(name)
        return result

    def _extract_tags(self, content: Dict[str, Any], tool_names: Optional[List[str]] = None) -> List[str]:
        tags: List[str] = []

        if content.get("task_type"):
            tags.append(content["task_type"])

        if content.get("agent_role"):
            tags.append(content["agent_role"])

        tags.extend(tool_names if tool_names is not None else self._extract_tool_names_from_calls(content))
        return self._unique_names(tags)

    def _extract_tools(self, content: Dict[str, Any], tool_names: Optional[List[str]] = None) -> List[str]:
        tools: List[str] = []

        if content.get("tools_used"):
            tools.extend(content.get("tools_used", []))

        tools.extend(tool_names if tool_names is not None else self._extract_tool_names_from_calls(content))
        return self._unique_names(tools)

    def evaluate_all(self) -> Dict[str, Any]:
        if not self.enabled:
            return {"success": False, "error": "curator disabled"}

        raw_sessions = self._db.session_get_by_status(SessionStatus.RAW.value)
        results = [self.evaluate_session(row["session_id"]) for row in raw_sessions]
        success_results = [r for r in results if "error" not in r]
        return {
            "total": len(results),
            "high_value": len([r for r in success_results if r.get("is_high_value")]),
            "low_value": len([r for r in success_results if not r.get("is_high_value")]),
            "results": results,
        }
