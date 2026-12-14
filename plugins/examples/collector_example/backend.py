# @file plugins/examples/collector_example/backend.py
# @brief Example collector plugin implementing SessionCollector protocol

from __future__ import annotations

import json
import logging
import os
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


class ExampleCollector:
    name = "collector-example"
    description = "Example collector plugin demonstrating the SessionCollector protocol"

    def __init__(self, config: Optional[Dict[str, Any]] = None) -> None:
        self.config = config or {}
        self.watch_folders: List[str] = list(self.config.get("watch_folders", []))

    def scan(self, folder_path: Optional[str] = None) -> List[str]:
        folders = [folder_path] if folder_path else self.watch_folders
        files: List[str] = []
        for folder in folders:
            if not folder or not os.path.exists(folder):
                continue
            for root, _dirs, filenames in os.walk(folder):
                for filename in filenames:
                    if filename.endswith(".example.json"):
                        files.append(os.path.join(root, filename))
        return files

    @staticmethod
    def can_parse(file_path: str) -> bool:
        return file_path.endswith(".example.json")

    def parse(self, file_path: str) -> Optional[Dict[str, Any]]:
        try:
            with open(file_path, "r", encoding="utf-8") as handle:
                data = json.load(handle)
            if not isinstance(data, dict):
                return None
            return data
        except Exception as exc:
            logger.error("[ExampleCollector] Failed to parse %s: %s", file_path, exc)
            return None
