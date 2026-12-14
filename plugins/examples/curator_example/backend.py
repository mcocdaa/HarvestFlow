# @file plugins/examples/curator_example/backend.py
# @brief Example curator plugin implementing SessionScorer protocol

from __future__ import annotations

from typing import Any, Dict, List, Optional

from core.constants import MAX_SCORE, MIN_SCORE


class ExampleCurator:
    name = "curator-example"
    description = "Example curator plugin demonstrating the SessionScorer protocol"

    def __init__(self, config: Optional[Dict[str, Any]] = None) -> None:
        self.config = config or {}

    def score(self, content: Dict[str, Any]) -> Dict[str, Any]:
        messages = content.get("messages", [])
        raw_score = 3 + (1 if len(messages) >= 6 else 0) + (1 if content.get("tools_used") else 0)
        clamped = max(MIN_SCORE, min(MAX_SCORE, raw_score))
        tags: List[str] = ["example"]
        if content.get("tools_used"):
            tags.append("tool-assisted")
        return {
            "score": clamped,
            "tags": tags,
            "score_reasons": [f"messages={len(messages)}"],
        }
