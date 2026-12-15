# @file plugins/examples/reviewer_example/backend.py
# @brief Example reviewer plugin implementing ReviewExtension protocol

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
]


def validate_review(
    session: Optional[Dict[str, Any]],
    action: str,
    extras: Optional[Dict[str, Any]] = None,
) -> Optional[str]:
    if action != "approve" or not session:
        return None
    messages = (session.get("content") or {}).get("messages", [])
    if len(messages) < 2:
        return "会话消息不足 2 条，不允许通过"
    return None


class ExampleReviewExtension:
    name = "reviewer-example"

    def extra_fields(self) -> List[Dict[str, Any]]:
        return list(EXAMPLE_FIELDS)

    def validate_review(
        self,
        session: Optional[Dict[str, Any]],
        action: str,
        extras: Optional[Dict[str, Any]] = None,
    ) -> Optional[str]:
        return validate_review(session, action, extras)
