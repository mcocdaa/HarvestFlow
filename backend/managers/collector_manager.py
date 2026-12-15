# @file backend/managers/collector_manager.py
# @brief Session collection manager powered by typed SessionCollector & SessionSanitizer protocols

from __future__ import annotations

import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from core import parsers
from core.protocols import PluginRegistry
from managers.base import BaseManager
from managers.session_manager import SessionManager

WATCH_CONFIG_FILENAME = "watch_folders.json"
DEFAULT_WATCH_INTERVAL = 30


class CollectorManager(BaseManager):
    """Scans directories, parses session files via builtin or plugin collectors, and manages background watching."""

    def __init__(
        self,
        sessions: SessionManager,
        registry: Optional[PluginRegistry] = None,
        data_dir: str | Path = "./data",
        watch_folders: Optional[List[str]] = None,
        watch_enabled: bool = False,
        watch_interval: int = DEFAULT_WATCH_INTERVAL,
        load_persisted_watch: bool = True,
    ) -> None:
        super().__init__()
        self._sessions = sessions
        self._registry = registry
        self._data_dir = Path(data_dir)
        self.watch_folders: List[str] = [f.strip() for f in (watch_folders or []) if f.strip()]
        self.watch_enabled: bool = bool(watch_enabled)
        self.watch_interval: int = watch_interval if watch_interval > 0 else DEFAULT_WATCH_INTERVAL
        self.last_runs: Dict[str, Dict[str, Any]] = {}
        self._watch_thread: Optional[threading.Thread] = None
        self._stop_event: Optional[threading.Event] = None

        if load_persisted_watch:
            self._load_watch_config()

    def _watch_config_path(self) -> Path:
        return self._data_dir / WATCH_CONFIG_FILENAME

    def _load_watch_config(self) -> None:
        path = self._watch_config_path()
        if not path.is_file():
            return
        try:
            with open(path, encoding="utf-8") as handle:
                config = json.load(handle)
        except (OSError, json.JSONDecodeError) as exc:
            self.logger.warning("Failed to read watch config %s: %s", path, exc)
            return

        folders = config.get("folders")
        if isinstance(folders, list):
            self.watch_folders = [str(folder) for folder in folders if str(folder).strip()]
        if isinstance(config.get("enabled"), bool):
            self.watch_enabled = config["enabled"]
        interval = config.get("interval")
        if isinstance(interval, int) and interval > 0:
            self.watch_interval = interval

    def _persist_watch_config(self) -> None:
        path = self._watch_config_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(
                {
                    "enabled": self.watch_enabled,
                    "interval": self.watch_interval,
                    "folders": self.watch_folders,
                },
                handle,
                ensure_ascii=False,
                indent=2,
            )

    def _sanitize(self, data: Dict[str, Any]) -> Dict[str, Any]:
        if self._registry is None:
            return data
        cleaned = data
        for sanitizer in self._registry.sanitizers:
            try:
                result = sanitizer.sanitize(cleaned)
                if isinstance(result, dict):
                    cleaned = result
            except Exception as exc:
                self.logger.error("Sanitizer %s failed: %s", getattr(sanitizer, "name", sanitizer), exc, exc_info=True)
        return cleaned

    def scan_folder(self, folder_path: Optional[str] = None) -> List[str]:
        """Scan for .json files and append files discovered by registered SessionCollector plugins."""
        target = folder_path if folder_path is not None else (self.watch_folders[0] if self.watch_folders else None)

        discovered: List[str] = []
        if target and os.path.exists(target):
            for root, _dirs, files in os.walk(target):
                for file in files:
                    if file.endswith(".json"):
                        discovered.append(os.path.join(root, file))

        if self._registry is not None:
            for collector in self._registry.collectors:
                try:
                    plugin_files = collector.scan(folder_path)
                    if plugin_files:
                        discovered.extend(plugin_files)
                except Exception as exc:
                    self.logger.error(
                        "Collector plugin %s scan failed: %s",
                        getattr(collector, "name", collector),
                        exc,
                        exc_info=True,
                    )

        return list(dict.fromkeys(discovered))

    def parse_session_file(self, file_path: str) -> Optional[Dict[str, Any]]:
        """Parse a session file using the first matching SessionCollector plugin or builtin JSON parser."""
        parsed: Optional[Dict[str, Any]] = None
        handled_by_plugin = False

        if self._registry is not None:
            for collector in self._registry.collectors:
                try:
                    if collector.can_parse(file_path):
                        handled_by_plugin = True
                        parsed = collector.parse(file_path)
                        if parsed is not None:
                            break
                except Exception as exc:
                    self.logger.error(
                        "Collector plugin %s parse failed for %s: %s",
                        getattr(collector, "name", collector),
                        file_path,
                        exc,
                        exc_info=True,
                    )

        if parsed is None and not handled_by_plugin:
            parsed = parsers.parse_json_file(file_path)

        if parsed is None or not isinstance(parsed, dict):
            return None

        return self._sanitize(parsed)

    @staticmethod
    def _build_session_record(file_path: str, session_data: Dict[str, Any]) -> Dict[str, Any]:
        record = dict(session_data)
        record["file_path"] = file_path
        existing_content = session_data.get("content")
        if isinstance(existing_content, dict) and "messages" in existing_content:
            record["content"] = dict(existing_content)
        else:
            record["content"] = dict(session_data)
        return record

    def _create_session(self, record: Dict[str, Any]) -> Optional[str]:
        try:
            self._sessions.create_session(record)
        except Exception as exc:
            self.logger.error("Failed to create session record: %s", exc)
            return None
        return record.get("session_id")

    def _import_parsed(self, file_path: str, session_data: Dict[str, Any]) -> Optional[str]:
        record = self._build_session_record(file_path, session_data)
        return self._create_session(record)

    def import_session(self, file_path: str) -> Optional[str]:
        session_data = self.parse_session_file(file_path)
        if not session_data:
            return None
        return self._import_parsed(file_path, session_data)

    def import_all(self, folder_path: Optional[str] = None) -> Dict[str, Any]:
        files = self.scan_folder(folder_path)

        imported: List[str] = []
        failed: List[str] = []
        skipped: List[str] = []

        for file_path in files:
            session_data = self.parse_session_file(file_path)
            if not session_data:
                failed.append(file_path)
                continue

            session_id = session_data.get("session_id")
            if session_id and self._sessions.get_session(session_id):
                skipped.append(session_id)
                continue

            created_id = self._import_parsed(file_path, session_data)
            if created_id is None:
                failed.append(file_path)
                continue
            imported.append(created_id)

        return {
            "total": len(files),
            "imported": len(imported),
            "skipped": len(skipped),
            "failed": len(failed),
            "session_ids": imported,
            "skipped_ids": skipped,
            "failed_files": failed,
        }

    def add_watch_folder(self, folder_path: str) -> None:
        if folder_path not in self.watch_folders:
            self.watch_folders.append(folder_path)
            self._persist_watch_config()

    def remove_watch_folder(self, folder_path: str) -> None:
        if folder_path in self.watch_folders:
            self.watch_folders.remove(folder_path)
            self.last_runs.pop(folder_path, None)
            self._persist_watch_config()

    def _is_watching(self) -> bool:
        return self._watch_thread is not None and self._watch_thread.is_alive()

    def get_watch_state(self) -> Dict[str, Any]:
        return {
            "enabled": self.watch_enabled,
            "running": self._is_watching(),
            "interval": self.watch_interval,
            "folders": list(self.watch_folders),
            "last_runs": dict(self.last_runs),
        }

    def set_watch_enabled(self, enabled: bool) -> Dict[str, Any]:
        self.watch_enabled = bool(enabled)
        self._persist_watch_config()
        if self.watch_enabled:
            self.start_watching()
        else:
            self.stop_watching()
        return self.get_watch_state()

    def start_watching(self) -> None:
        if self._is_watching():
            return
        self._stop_event = threading.Event()
        self._watch_thread = threading.Thread(
            target=self._watch_loop,
            name="harvestflow-watcher",
            daemon=True,
        )
        self._watch_thread.start()
        self.logger.info(
            "Directory watcher started: interval=%ds, folders=%s",
            self.watch_interval,
            self.watch_folders,
        )

    def stop_watching(self) -> None:
        if self._stop_event is not None:
            self._stop_event.set()
        if self._watch_thread is not None and self._watch_thread.is_alive():
            self._watch_thread.join(timeout=5)
        self._watch_thread = None
        self._stop_event = None

    def _watch_loop(self) -> None:
        while self._stop_event is not None and not self._stop_event.wait(self.watch_interval):
            try:
                self.watch_run_once()
            except Exception as exc:
                self.logger.error("Directory watcher run failed: %s", exc, exc_info=True)

    def watch_run_once(self) -> Dict[str, Dict[str, Any]]:
        results: Dict[str, Dict[str, Any]] = {}
        for folder in list(self.watch_folders):
            try:
                result = self.import_all(folder)
            except Exception as exc:
                self.logger.error("Watch import failed for %s: %s", folder, exc, exc_info=True)
                result = {"total": 0, "imported": 0, "skipped": 0, "failed": 0, "error": str(exc)}
            result = {**result, "at": datetime.now(timezone.utc).isoformat()}
            self.last_runs[folder] = result
            results[folder] = result
        return results

    def import_from_text(self, content_str: str, filename: str = "upload.json") -> Dict[str, Any]:
        records = parsers.parse_multiformat_content(content_str, source_name=filename)
        imported: List[str] = []
        skipped: List[str] = []
        failed: List[str] = []

        for record in records:
            record = self._sanitize(record)
            if not isinstance(record, dict):
                failed.append("unknown")
                continue

            session_id = record.get("session_id")
            if session_id and self._sessions.get_session(session_id):
                skipped.append(session_id)
                continue

            created_id = self._import_parsed(filename, record)
            if created_id:
                imported.append(created_id)
            else:
                failed.append(session_id or "unknown")

        return {
            "total": len(records),
            "imported": len(imported),
            "skipped": len(skipped),
            "failed": len(failed),
            "session_ids": imported,
            "skipped_ids": skipped,
        }
