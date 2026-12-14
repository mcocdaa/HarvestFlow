# @file plugins/reviewers/example/backend.py
# @brief Example reviewer extension: custom schema fields and pre-approval validation

from __future__ import annotations

from typing import Any, Dict, List, Optional

EXAMPLE_FIELDS: List[Dict[str, Any]] = [
    {
        "name": "data_quality",
        "label": "数据质量",
        "type": "select",
        "options": ["优秀", "良好", "一般", "较差"],
        "required": False,
    },
    {
        "name": "use_case",
        "label": "使用场景",
        "type": "text",
        "placeholder": "请输入该会话的使用场景",
        "required": False,
    },
    {
        "name": "needs_review",
        "label": "需要复查",
        "type": "checkbox",
        "required": False,
    },
]


def validate_review(
    session: Optional[Dict[str, Any]],
    action: str,
    extras: Optional[Dict[str, Any]] = None,
) -> Optional[str]:
    """Return an error message to reject approval, or None to allow."""
    if action != "approve" or not session:
        return None

    messages = (session.get("content") or {}).get("messages", [])
    if len(messages) < 2:
        return "会话消息不足 2 条，不允许通过"

    if (extras or {}).get("data_quality") == "较差":
        return "数据质量标记为「较差」时不允许直接通过"

    return None


class ExampleReviewExtension:
    """Typed ReviewExtension plugin implementation."""

    name = "reviewer_example"

    def extra_fields(self) -> List[Dict[str, Any]]:
        return list(EXAMPLE_FIELDS)

    def validate_review(
        self,
        session: Optional[Dict[str, Any]],
        action: str,
        extras: Optional[Dict[str, Any]] = None,
    ) -> Optional[str]:
        return validate_review(session, action, extras)
