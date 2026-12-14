# @file plugins/curators/openclaw/backend.py
# @brief OpenClaw 会话审核器插件
# @create 2026-03-18

import re
import logging
from typing import Dict, List, Any

logger = logging.getLogger(__name__)

DEFAULT_BASE_SCORE = 2
MIN_DECISION_CHAIN_LENGTH = 3
MIN_MESSAGE_COUNT = 20
HIGH_VALUE_SCORE_THRESHOLD = 4
MIN_SCORE = 1
MAX_SCORE = 5

_TOOL_ERROR_PATTERN = re.compile(
    r"(?:\berror\s*:|\btraceback\b|\bexception\s*:|\bcommand failed\b|\bfailed with error\b|\bexit\s+(?:code\s+)?[1-9]\d*\b)",
    re.IGNORECASE,
)


def _extract_message_text(content: Any) -> str:
    """Safely extract plain text from string or structured list message content."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: List[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                text = item.get("text")
                if isinstance(text, str):
                    parts.append(text)
        return "\n".join(parts)
    return ""


def _looks_like_tool_error(text: str) -> bool:
    return bool(text and _TOOL_ERROR_PATTERN.search(text))


class OpenClawCurator:
    name = "openclaw"
    description = "OpenClaw-specific curator - scores sessions based on tool calls, decision chains, and outputs"

    FILE_EXTENSIONS = [".py", ".ts", ".js", ".json", ".md", ".yaml", ".yml", ".txt", ".sh", ".sql", ".xml", ".html", ".css"]

    def __init__(self, config: Dict = None):
        self.config = config or {}

    def score(self, content: Dict[str, Any]) -> Dict[str, Any]:
        """Implement SessionScorer protocol."""
        return self.evaluate(content)

    def evaluate(self, session: Dict) -> Dict[str, Any]:
        """评估会话并返回评分结果

        Args:
            session: 会话数据

        Returns:
            评估结果字典
        """
        score = DEFAULT_BASE_SCORE
        score_reasons = ["基础分"]

        if self._check_tool_call_success(session):
            score += 1
            score_reasons.append("工具调用成功")

        if self._check_decision_chain(session):
            score += 1
            score_reasons.append(f"多步决策链 (≥{MIN_DECISION_CHAIN_LENGTH}轮)")

        if self._check_explicit_output(session):
            score += 1
            score_reasons.append("明确的最终输出")

        message_count = session.get("message_count", 0)
        if message_count > MIN_MESSAGE_COUNT:
            score += 1
            score_reasons.append(f"消息数较多 ({message_count})")

        score = max(MIN_SCORE, min(score, MAX_SCORE))
        is_high_value = score >= HIGH_VALUE_SCORE_THRESHOLD
        tags = self._extract_tags(session)

        return {
            "score": score,
            "is_high_value": is_high_value,
            "tags": tags,
            "score_reasons": score_reasons,
        }

    def _check_tool_call_success(self, session: Dict) -> bool:
        """检查是否有工具调用成功（has_tool_calls=True 且无 error）

        Args:
            session: 会话数据

        Returns:
            是否有成功的工具调用
        """
        if not session.get("has_tool_calls", False):
            return False

        messages = session.get("messages", [])
        has_tool_use = False
        for msg in messages:
            if not isinstance(msg, dict):
                continue

            if msg.get("role") == "tool":
                if msg.get("is_error"):
                    return False
                msg_content = _extract_message_text(msg.get("content", ""))
                if _looks_like_tool_error(msg_content):
                    return False

            blocks = []
            if isinstance(msg.get("tool_calls"), list):
                blocks.extend(msg["tool_calls"])
            if isinstance(msg.get("content"), list):
                blocks.extend(msg["content"])

            for tc in blocks:
                if not isinstance(tc, dict):
                    continue
                tc_type = tc.get("type", "")
                if tc_type == "tool_result":
                    if tc.get("is_error"):
                        return False
                    content_text = _extract_message_text(tc.get("content", ""))
                    if _looks_like_tool_error(content_text):
                        return False
                elif tc_type == "tool_use":
                    has_tool_use = True

        return has_tool_use

    def _check_decision_chain(self, session: Dict) -> bool:
        """检查是否有 ≥3 轮 assistant 消息（每轮含 tool_use）

        Args:
            session: 会话数据

        Returns:
            是否有多步决策链
        """
        messages = session.get("messages", [])
        assistant_with_tool_count = 0

        for msg in messages:
            if msg.get("role") != "assistant":
                continue

            content = msg.get("content", "")
            tool_calls = msg.get("tool_calls", [])

            has_tool_use = False
            if isinstance(content, list):
                for item in content:
                    if isinstance(item, dict) and item.get("type") == "tool_use":
                        has_tool_use = True
                        break

            if not has_tool_use and tool_calls:
                for tc in tool_calls:
                    if isinstance(tc, dict) and tc.get("type") == "tool_use":
                        has_tool_use = True
                        break

            if has_tool_use:
                assistant_with_tool_count += 1

            if assistant_with_tool_count >= MIN_DECISION_CHAIN_LENGTH:
                return True

        return False

    def _check_explicit_output(self, session: Dict) -> bool:
        """检查 assistant 消息中是否包含代码块或文件路径

        Args:
            session: 会话数据

        Returns:
            是否有明确的输出
        """
        messages = session.get("messages", [])

        for msg in messages:
            if not isinstance(msg, dict) or msg.get("role") != "assistant":
                continue

            content = _extract_message_text(msg.get("content", ""))
            if not content:
                continue

            code_block_count = content.count("```")
            if code_block_count >= 2:
                return True

            if self._has_file_path(content):
                return True

        return False

    def _has_file_path(self, text: str) -> bool:
        """检查文本中是否包含文件路径

        Args:
            text: 文本

        Returns:
            是否包含文件路径
        """
        for ext in self.FILE_EXTENSIONS:
            pattern = rf'[\w\\/:][\w\s\\/:-]*\.{ext[1:]}(\s|$)'
            if re.search(pattern, text, re.IGNORECASE):
                return True
        return False

    def _extract_tags(self, session: Dict) -> List[str]:
        """从 agent_id、tools_used、内容关键词提取标签

        Args:
            session: 会话数据

        Returns:
            标签列表
        """
        tags = []

        agent_id = session.get("agent_id")
        if agent_id:
            tags.append(f"agent:{agent_id}")

        tools_used = session.get("tools_used", [])
        for tool in tools_used:
            tags.append(f"tool:{tool}")

        messages = session.get("messages", [])
        all_content = ""
        for msg in messages:
            if not isinstance(msg, dict):
                continue
            text = _extract_message_text(msg.get("content", ""))
            if text:
                all_content += text.lower() + " "

        keyword_tags = {
            "bug": "bug-fix",
            "fix": "bug-fix",
            "error": "bug-fix",
            "feature": "feature",
            "implement": "feature",
            "test": "testing",
            "review": "review",
            "refactor": "refactor",
            "optimize": "optimization",
            "security": "security",
            "config": "config",
            "deploy": "deployment",
        }

        for keyword, tag in keyword_tags.items():
            if keyword in all_content and tag not in tags:
                tags.append(tag)

        return list(set(tags))
