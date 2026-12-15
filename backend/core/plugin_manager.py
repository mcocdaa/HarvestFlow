# @file backend/core/plugin_manager.py
# @brief Explicit plugin discovery, typed registration, and structured YAML state persistence

from __future__ import annotations

import importlib
import importlib.util
import logging
import os
import sys
import tempfile
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

from core.protocols import PluginContext, PluginRegistry
from core.settings import ROOT_DIR, Settings


class PluginManager:
    """Manages plugin discovery, typed registration, and structured plugins.yaml updates.

    No filesystem I/O occurs at import time or in __init__; call discover() and
    load_enabled() explicitly during AppContainer construction.
    """

    def __init__(
        self,
        plugins_dir: Optional[Path] = None,
        registry: Optional[PluginRegistry] = None,
        settings: Optional[Settings] = None,
    ) -> None:
        self.logger = logging.getLogger(__name__)
        self.settings = settings or Settings()
        self.registry = registry if registry is not None else PluginRegistry()
        self.plugins_dir: Optional[Path] = (
            Path(plugins_dir).resolve() if plugins_dir is not None else self.settings.resolved_plugins_dir
        )
        self.plugins: Dict[str, Dict[str, Any]] = {}
        self.loaded_plugins: Dict[str, Dict[str, Any]] = {}
        self.plugin_modules: Dict[str, Any] = {}
        self._registry_lock = threading.Lock()

    def discover(self) -> Dict[str, Dict[str, Any]]:
        """Read plugins.yaml and plugin manifests without importing plugin code."""
        self.plugins = self._load_registry()
        self.logger.info("[PluginManager] Discovered %d plugins", len(self.plugins))
        return self.plugins

    def load_enabled(self) -> None:
        """Load and register all enabled plugins into self.registry."""
        if not self.plugins_dir:
            self.logger.warning("Plugins directory is not configured; skipping plugin loading")
            return

        self.loaded_plugins = {}
        self.plugin_modules = {}
        self._ensure_import_paths()

        for key, info in self.plugins.items():
            if not info.get("enabled", True):
                continue
            self.load_plugin(key)

    def load_plugin(self, key: str) -> bool:
        """Load and register a single plugin by registry key."""
        info = self.plugins.get(key)
        if not info or not info.get("enabled", False):
            return False

        self._ensure_import_paths()
        module_name = self._module_name(key)
        self.registry.unregister(key)

        try:
            module = self._import_plugin_module(info, module_name)
            register_fn = getattr(module, "register", None)
            if callable(register_fn):
                manifest = info.get("manifest", {})
                context = PluginContext(
                    plugin_key=key,
                    settings=self.settings,
                    manifest=manifest,
                    config=dict(manifest.get("config", {}) or {}),
                    plugin_path=Path(info["path"]),
                )
                register_fn(self.registry, context)
            else:
                self.logger.warning("Plugin %s does not expose a register(registry, context) function", key)

            self.loaded_plugins[key] = info
            self.plugin_modules[key] = module
            self.logger.info("Loaded plugin: %s (%s)", info["name"], key)
            return True
        except Exception as exc:
            self.logger.error("Failed to load plugin %s: %s", key, exc, exc_info=True)
            self.registry.unregister(key)
            self._evict_module(module_name)
            self.plugin_modules.pop(key, None)
            self.loaded_plugins.pop(key, None)
            return False

    def unload_plugin(self, key: str) -> None:
        """Unregister all typed extensions for plugin_key and evict its module."""
        self.registry.unregister(key)
        self._evict_module(self._module_name(key))
        self.plugin_modules.pop(key, None)
        self.loaded_plugins.pop(key, None)

    def _ensure_import_paths(self) -> None:
        root = str(self.settings.root_dir or ROOT_DIR)
        if root not in sys.path:
            sys.path.insert(0, root)
        if self.plugins_dir is not None:
            plugins_parent = str(self.plugins_dir.parent)
            if plugins_parent not in sys.path:
                sys.path.insert(0, plugins_parent)

    def _import_plugin_module(self, info: Dict[str, Any], module_name: str) -> Any:
        plugin_path = Path(info["path"]).resolve()
        # Prefer file-based loading when plugins_dir lives outside the default package root
        # (for example, in isolated temp directories during tests) so we never accidentally
        # import a real repo plugin of the same name from sys.modules.
        default_plugins_root = (self.settings.root_dir / "plugins").resolve()
        if self.plugins_dir is not None and self.plugins_dir.resolve() != default_plugins_root:
            return self._load_from_file(plugin_path, module_name)

        try:
            return importlib.import_module(module_name)
        except ModuleNotFoundError:
            return self._load_from_file(plugin_path, module_name)

    def _load_from_file(self, plugin_path: Path, module_name: str) -> Any:
        module_file: Optional[Path] = None
        if plugin_path.is_file() and plugin_path.suffix == ".py":
            module_file = plugin_path
        elif plugin_path.is_dir():
            init_file = plugin_path / "__init__.py"
            if init_file.exists():
                module_file = init_file

        if module_file is None:
            raise ImportError(f"Plugin entrypoint not found: {plugin_path}")

        spec = importlib.util.spec_from_file_location(module_name, module_file)
        if spec is None or spec.loader is None:
            raise ImportError(f"Cannot build module spec for plugin: {module_file}")

        module = importlib.util.module_from_spec(spec)
        sys.modules[module_name] = module
        spec.loader.exec_module(module)
        return module

    @staticmethod
    def _evict_module(module_name: str) -> None:
        to_remove = [
            name for name in list(sys.modules)
            if name == module_name or name.startswith(module_name + ".")
        ]
        for name in to_remove:
            sys.modules.pop(name, None)

    @staticmethod
    def _module_name(key: str) -> str:
        return f"plugins.{key.replace(os.sep, '.').replace('/', '.')}"

    def _resolve_plugin_path(self, key: str, cfg: Dict[str, Any]) -> Path:
        assert self.plugins_dir is not None
        if "path" in cfg:
            path = Path(cfg["path"])
            if not path.is_absolute():
                path = (self.plugins_dir / path).resolve()
            else:
                path = path.resolve()
            return path
        return (self.plugins_dir / key).resolve()

    def _read_yaml(self, path: Path) -> Optional[Dict[str, Any]]:
        try:
            with open(path, "r", encoding="utf-8") as handle:
                loaded = yaml.safe_load(handle)
                if loaded is None:
                    return {}
                if not isinstance(loaded, dict):
                    self.logger.error("Expected YAML mapping in %s, got %s", path, type(loaded).__name__)
                    return None
                return loaded
        except Exception as exc:
            self.logger.error("Failed to read YAML file %s: %s", path, exc, exc_info=True)
            return None

    def _read_manifest(self, path: Path) -> Optional[Dict[str, Any]]:
        if path.is_dir():
            return self._read_yaml(path / "plugin.yaml")
        return {"name": path.stem, "type": "unknown", "backend_entry": path.name}

    def _load_entry(self, key: str, cfg: Any) -> Optional[Dict[str, Any]]:
        if not isinstance(cfg, dict):
            return None

        path = self._resolve_plugin_path(key, cfg)

        if not cfg.get("enabled", True):
            manifest: Dict[str, Any] = {}
            if path.is_dir():
                manifest = self._read_yaml(path / "plugin.yaml") or {}
            elif path.suffix == ".py":
                manifest = self._read_manifest(path) or {}
            return {
                "enabled": False,
                "path": str(path) if path.exists() else "",
                "name": manifest.get("name", key.split("/")[-1]),
                "type": manifest.get("type", "unknown"),
                "manifest": manifest,
            }

        if not path.exists():
            self.logger.warning("Plugin path does not exist: %s; skipping %s", path, key)
            return None

        if path.is_dir():
            plugin_yaml = path / "plugin.yaml"
            if not plugin_yaml.exists():
                self.logger.warning("Plugin manifest missing: %s; skipping %s", plugin_yaml, key)
                return None
            manifest_loaded = self._read_yaml(plugin_yaml)
            if manifest_loaded is None:
                return None
            manifest = manifest_loaded
        elif path.suffix == ".py":
            manifest = self._read_manifest(path) or {}
        else:
            self.logger.warning("Plugin path is neither directory nor .py file: %s; skipping %s", path, key)
            return None

        return {
            "enabled": True,
            "path": str(path),
            "name": manifest.get("name", key.split("/")[-1] if "/" in key else key),
            "type": manifest.get("type", "unknown"),
            "manifest": manifest,
        }

    def _load_registry(self) -> Dict[str, Dict[str, Any]]:
        if not self.plugins_dir or not self.plugins_dir.exists():
            self.logger.warning("Plugins directory does not exist or is unset; skipping discovery")
            return {}

        registry_path = self.plugins_dir / "plugins.yaml"
        if not registry_path.exists():
            self.logger.debug("Plugin registry file not found: %s", registry_path)
            return {}

        data = self._read_yaml(registry_path)
        if data is None:
            return {}

        plugins_section = data.get("plugins")
        if not isinstance(plugins_section, dict):
            return {}

        discovered: Dict[str, Dict[str, Any]] = {}
        for key, cfg in plugins_section.items():
            try:
                entry = self._load_entry(key, cfg)
            except Exception as exc:
                self.logger.error("Error processing plugin %s: %s", key, exc, exc_info=True)
                continue
            if entry is not None:
                discovered[key] = entry
        return discovered

    def get_plugin_secrets(self) -> List[Dict[str, Any]]:
        secrets: List[Dict[str, Any]] = []
        for info in self.plugins.values():
            manifest = info.get("manifest", {})
            for secret in manifest.get("secrets", []) or []:
                name = secret.get("name")
                if not name:
                    continue
                secrets.append({
                    "name": name,
                    "description": secret.get("description", ""),
                    "level": secret.get("level", "optional"),
                    "default": secret.get("default", None),
                    "source": info["name"],
                })
        return secrets

    def _set_enabled_in_yaml(self, key: str, enabled: bool) -> bool:
        """Update plugin enabled flag via structured YAML parse + atomic replace."""
        if not self.plugins_dir:
            return False
        registry_path = self.plugins_dir / "plugins.yaml"
        if not registry_path.exists():
            return False

        with self._registry_lock:
            data = self._read_yaml(registry_path)
            if data is None:
                return False

            plugins_section = data.get("plugins")
            if not isinstance(plugins_section, dict) or key not in plugins_section:
                self.logger.warning("Plugin key %s not found in %s", key, registry_path)
                return False

            entry = plugins_section[key]
            if entry is None:
                entry = {}
            elif not isinstance(entry, dict):
                self.logger.warning("Plugin entry %s in %s is not a mapping", key, registry_path)
                return False

            entry["enabled"] = bool(enabled)
            plugins_section[key] = entry

            serialized = yaml.safe_dump(
                data,
                sort_keys=False,
                allow_unicode=True,
                default_flow_style=False,
            )

            tmp_path: Optional[Path] = None
            try:
                fd, tmp_name = tempfile.mkstemp(
                    prefix=".plugins.yaml.",
                    suffix=".tmp",
                    dir=str(registry_path.parent),
                )
                tmp_path = Path(tmp_name)
                with os.fdopen(fd, "w", encoding="utf-8") as handle:
                    handle.write(serialized)
                os.replace(tmp_path, registry_path)
                return True
            except Exception as exc:
                self.logger.error("Failed to write %s: %s", registry_path, exc)
                if tmp_path is not None and tmp_path.exists():
                    try:
                        tmp_path.unlink()
                    except OSError:
                        pass
                return False

    def set_enabled(self, plugin_key: str, enabled: bool) -> bool:
        """Toggle plugin enabled state, persist structurally to plugins.yaml, and hot-load/unload only that plugin."""
        if plugin_key not in self.plugins or not self.plugins_dir:
            return False

        registry_path = self.plugins_dir / "plugins.yaml"
        if not registry_path.exists():
            return False

        if not self._set_enabled_in_yaml(plugin_key, enabled):
            return False

        if not enabled:
            self.unload_plugin(plugin_key)

        self.plugins = self._load_registry()

        if enabled:
            self.load_plugin(plugin_key)

        self.logger.info("Plugin %s %s", plugin_key, "enabled" if enabled else "disabled")
        return True

    @staticmethod
    def _display_name(key: str, manifest: Dict[str, Any]) -> str:
        return manifest.get("name", key.split("/")[-1] if "/" in key else key)

    @staticmethod
    def _plugin_type(key: str, manifest: Dict[str, Any]) -> str:
        if "/" in key:
            return key.split("/")[0]
        return manifest.get("type", "unknown")

    def get_all(self) -> List[Dict[str, Any]]:
        result = []
        for key, info in self.plugins.items():
            manifest = info.get("manifest", {})
            result.append({
                "key": key,
                "plugin_type": self._plugin_type(key, manifest),
                "enabled": info.get("enabled", True),
                "name": self._display_name(key, manifest),
                "version": manifest.get("version", ""),
                "description": manifest.get("description", ""),
                "author": manifest.get("author", ""),
                "type": manifest.get("type", "unknown"),
            })
        return result
