# @file backend/managers/exporter_manager.py
# @brief Dataset exporter manager (ShareGPT, Alpaca, OpenAI Messages, DPO JSONL + ZIP)

from __future__ import annotations

import io
import json
import os
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.constants import DEFAULT_HISTORY_LIMIT, ExportFormat
from core.database_manager import DatabaseManager
from managers.base import BaseManager

DEFAULT_FORMAT = ExportFormat.SHAREGPT.value
FORMAT_SHAREGPT = ExportFormat.SHAREGPT.value
FORMAT_ALPACA = ExportFormat.ALPACA.value
FORMAT_OPENAI = ExportFormat.OPENAI.value
FORMAT_DPO = ExportFormat.DPO.value
DEFAULT_VERSION = "v1"
EXPORT_FILE_SUFFIX = ".jsonl"
ROLE_USER = "user"
ROLE_ASSISTANT = "assistant"
ROLE_GPT = "gpt"
ROLE_SYSTEM = "system"


class ExporterManager(BaseManager):
    """Exports approved sessions into SFT/DPO JSONL files and tracks export history."""

    def __init__(
        self,
        db: DatabaseManager,
        default_format: str | ExportFormat = ExportFormat.SHAREGPT,
        output_dir: str | Path = "./data/export",
    ) -> None:
        super().__init__()
        self._db = db
        self.default_format: str = (
            default_format.value if isinstance(default_format, ExportFormat) else str(default_format)
        )
        self.output_dir: str = str(output_dir)

    def export(
        self,
        format: Optional[str] = None,
        min_score: Optional[int] = None,
        agent_role: Optional[str] = None,
        task_type: Optional[str] = None,
        tags: Optional[List[str]] = None,
        version: str = DEFAULT_VERSION,
    ) -> Dict[str, Any]:
        if format is None:
            format = self.default_format
        elif isinstance(format, ExportFormat):
            format = format.value

        filters = {
            "min_score": min_score,
            "agent_role": agent_role,
            "task_type": task_type,
            "tags": tags,
        }

        sessions = self._db.session_get_for_export(**filters)
        if not sessions:
            return {
                "success": False,
                "message": "No sessions found with the given filters",
                "record_count": 0,
            }

        if format == FORMAT_SHAREGPT:
            data = self._convert_to_sharegpt(sessions)
        elif format == FORMAT_ALPACA:
            data = self._convert_to_alpaca(sessions)
        elif format == FORMAT_OPENAI:
            data = self._convert_to_openai(sessions)
        elif format == FORMAT_DPO:
            data = self._convert_to_dpo(sessions)
        else:
            return {
                "success": False,
                "message": f"Unsupported format: {format}",
            }

        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        random_suffix = uuid.uuid4().hex[:8]
        filename = f"{format}_{timestamp}_{version}_{random_suffix}.jsonl"
        file_path = os.path.join(self.output_dir, filename)

        os.makedirs(self.output_dir, exist_ok=True)

        try:
            with open(file_path, "w", encoding="utf-8") as handle:
                for item in data:
                    handle.write(json.dumps(item, ensure_ascii=False) + "\n")

            try:
                self._db.export_record_create(
                    export_format=format,
                    file_path=file_path,
                    filters=filters,
                    record_count=len(data),
                    version=version,
                )
            except Exception as exc:
                self.logger.warning("Failed to create export record: %s", exc, exc_info=True)
        except Exception as exc:
            return {
                "success": False,
                "message": f"Failed to write file: {exc}",
            }

        return {
            "success": True,
            "file_path": file_path,
            "filename": filename,
            "record_count": len(data),
            "format": format,
            "version": version,
        }

    def _convert_to_sharegpt(self, sessions: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        result = []
        for session in sessions:
            content = session.get("content")
            if not content or not isinstance(content, dict):
                continue

            messages = content.get("messages", [])
            if not messages:
                continue

            conversations = []
            for msg in messages:
                role = msg.get("role", ROLE_USER)
                if role == ROLE_ASSISTANT:
                    role = ROLE_GPT

                content_text = msg.get("content", "")
                if isinstance(content_text, list):
                    content_text = str(content_text)

                conversations.append({"from": role, "value": content_text})

            result.append({
                "conversations": conversations,
                "system": content.get("system_prompt", ""),
                "tools": content.get("tools", []),
            })
        return result

    def _convert_to_alpaca(self, sessions: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        result = []
        for session in sessions:
            content = session.get("content")
            if not content or not isinstance(content, dict):
                continue

            messages = content.get("messages", [])
            if not messages:
                continue

            instruction = ""
            input_text = ""
            output_text = ""

            for msg in messages:
                role = msg.get("role", "")
                msg_content = msg.get("content", "")
                if isinstance(msg_content, list):
                    msg_content = str(msg_content)

                if role == ROLE_SYSTEM:
                    instruction = msg_content
                elif role == ROLE_USER and not input_text:
                    input_text = msg_content
                elif role == ROLE_ASSISTANT:
                    output_text = msg_content

            if output_text:
                result.append({
                    "instruction": instruction or input_text,
                    "input": input_text if instruction else "",
                    "output": output_text,
                })
        return result

    def _convert_to_openai(self, sessions: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        result = []
        for session in sessions:
            content = session.get("content")
            if not content or not isinstance(content, dict):
                continue

            messages = content.get("messages", [])
            if not messages:
                continue

            openai_messages = []
            system_prompt = content.get("system_prompt", "")
            if system_prompt and not (messages and messages[0].get("role") == ROLE_SYSTEM):
                openai_messages.append({"role": ROLE_SYSTEM, "content": system_prompt})

            for msg in messages:
                role = msg.get("role", ROLE_USER)
                msg_content = msg.get("content", "")
                if isinstance(msg_content, list):
                    msg_content = str(msg_content)

                entry: Dict[str, Any] = {"role": role, "content": msg_content}
                if msg.get("tool_calls"):
                    entry["tool_calls"] = msg["tool_calls"]
                if msg.get("name"):
                    entry["name"] = msg["name"]
                openai_messages.append(entry)

            record: Dict[str, Any] = {"messages": openai_messages}
            if content.get("tools"):
                record["tools"] = content["tools"]
            result.append(record)
        return result

    def _convert_to_dpo(self, sessions: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        result = []
        for session in sessions:
            content = session.get("content")
            if not content or not isinstance(content, dict):
                continue

            messages = content.get("messages", [])
            if not messages or not isinstance(messages, list):
                continue

            review_meta = session.get("review_meta") if isinstance(session.get("review_meta"), dict) else {}
            system_prompt = content.get("system_prompt", "")

            last_asst_idx = -1
            assistant_msg = ""
            explicit_msg_rejected = None
            for idx in range(len(messages) - 1, -1, -1):
                msg = messages[idx]
                if isinstance(msg, dict) and msg.get("role") == ROLE_ASSISTANT:
                    last_asst_idx = idx
                    text = msg.get("content", "")
                    assistant_msg = str(text) if isinstance(text, list) else str(text or "")
                    if msg.get("rejected"):
                        explicit_msg_rejected = msg.get("rejected")
                    break

            if last_asst_idx <= 0:
                continue

            context_messages = messages[:last_asst_idx]
            non_system_context = []
            last_user_msg = ""
            for msg in context_messages:
                if not isinstance(msg, dict):
                    continue
                role = msg.get("role", "")
                text = msg.get("content", "")
                text_str = str(text) if isinstance(text, list) else str(text or "")
                if role == ROLE_SYSTEM:
                    if not system_prompt:
                        system_prompt = text_str
                    continue
                non_system_context.append({"role": role, "content": text_str})
                if role == ROLE_USER:
                    last_user_msg = text_str

            if not last_user_msg:
                continue

            chosen_meta = review_meta.get("chosen")
            chosen = str(chosen_meta) if chosen_meta is not None and str(chosen_meta).strip() else assistant_msg

            rejected_raw = (
                review_meta.get("rejected")
                or review_meta.get("original_response")
                or review_meta.get("rejected_response")
                or content.get("rejected")
                or explicit_msg_rejected
            )
            if not rejected_raw or not str(rejected_raw).strip():
                continue

            rejected = str(rejected_raw)
            if not chosen or not chosen.strip() or chosen.strip() == rejected.strip():
                continue

            if len(non_system_context) > 1:
                prompt_text = "\n".join(f"{m['role']}: {m['content']}" for m in non_system_context)
                prior_input = "\n".join(f"{m['role']}: {m['content']}" for m in non_system_context[:-1])
            else:
                prompt_text = last_user_msg
                prior_input = ""

            result.append({
                "instruction": last_user_msg,
                "input": prior_input,
                "system": system_prompt,
                "prompt": prompt_text,
                "history": non_system_context,
                "chosen": chosen,
                "rejected": rejected,
                "session_id": session.get("session_id"),
            })
        return result

    def get_export_history(self, limit: int = DEFAULT_HISTORY_LIMIT) -> List[Dict[str, Any]]:
        return self._db.export_record_get_history(limit=limit)

    def resolve_export_file(self, filename: str) -> str:
        if not filename or os.path.basename(filename) != filename or not filename.endswith(EXPORT_FILE_SUFFIX):
            raise ValueError("Invalid filename")

        export_dir = os.path.realpath(self.output_dir)
        file_path = os.path.realpath(os.path.join(export_dir, filename))
        if os.path.dirname(file_path) != export_dir or not os.path.isfile(file_path):
            raise FileNotFoundError(filename)
        return file_path

    def build_export_zip(self, filenames: List[str]) -> bytes:
        if not filenames:
            raise ValueError("No files to download")

        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            for filename in dict.fromkeys(filenames):
                file_path = self.resolve_export_file(filename)
                archive.write(file_path, arcname=os.path.basename(file_path))
        return buffer.getvalue()
