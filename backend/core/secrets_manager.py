# @file backend/core/secrets_manager.py
# @brief Secrets manager with local client fallback and typed plugin client factories

from __future__ import annotations

import base64
import logging
import secrets
import threading
import time
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Type

import yaml

from core.protocols import PluginRegistry
from core.settings import Settings

SECRET_TOKEN_BYTES = 24
REFRESH_WAIT_MAX_ITERATIONS = 50
REFRESH_WAIT_INTERVAL = 0.1


class BaseSecretsClient(ABC):
    """Abstract base class for secrets providers."""

    @abstractmethod
    def init(self, settings: Settings) -> bool:
        """Initialize client connection. Return True on success."""
        pass

    @abstractmethod
    def get_secret(self, name: str) -> Optional[str]:
        """Fetch a secret value by name."""
        pass

    @abstractmethod
    def set_secret(self, name: str, value: str) -> bool:
        """Store a secret value by name."""
        pass

    @abstractmethod
    def is_available(self) -> bool:
        """Return True if the provider is ready for reads/writes."""
        pass


class LocalSecretsClient(BaseSecretsClient):
    """In-memory local secrets client used when no external secret manager is configured."""

    def __init__(self) -> None:
        self._secrets: Dict[str, str] = {}
        self._connected = True

    def init(self, settings: Settings) -> bool:
        self._connected = True
        return True

    def get_secret(self, name: str) -> Optional[str]:
        return self._secrets.get(name)

    def set_secret(self, name: str, value: str) -> bool:
        self._secrets[name] = value
        return True

    def is_available(self) -> bool:
        return self._connected


class SecretsManager:
    """Per-container secrets manager with TTL cache and concurrent refresh deduplication."""

    def __init__(
        self,
        settings: Optional[Settings] = None,
        registry: Optional[PluginRegistry] = None,
        client_class: Type[BaseSecretsClient] = LocalSecretsClient,
    ) -> None:
        self.logger = logging.getLogger(__name__)
        self.settings = settings or Settings()
        self.registry = registry
        self.secrets_yaml_path: str = str(self.settings.secrets_yaml) if self.settings.secrets_yaml else ""
        self.cache_ttl: int = self.settings.secrets_cache_ttl
        self.client: Optional[BaseSecretsClient] = None
        self.sdk_available: bool = False
        self.secret_defs: List[Dict[str, Any]] = []
        self.secrets_cache: Dict[str, Tuple[str, float]] = {}
        self._refresh_events: Dict[str, threading.Event] = {}
        self._refresh_lock = threading.Lock()
        self._client_class: Type[BaseSecretsClient] = client_class
        self._registered_clients: Dict[str, Type[BaseSecretsClient]] = {}

    def register_client(self, name: str, client_class: Type[BaseSecretsClient]) -> None:
        self._registered_clients[name] = client_class
        self.logger.info("Registered secrets client: %s", name)

    def set_client_class(self, client_class: Type[BaseSecretsClient]) -> None:
        self._client_class = client_class
        self.logger.info("Configured default secrets client: %s", client_class.__name__)

    def _resolve_client(self) -> BaseSecretsClient:
        if self.registry is not None:
            for factory in self.registry.secrets_client_factories:
                try:
                    plugin_client = factory(self.settings)
                except Exception as exc:
                    self.logger.warning("Secrets client plugin factory failed: %s", exc)
                    continue
                if plugin_client is not None:
                    return plugin_client
        return self._client_class()

    def initialize(self, plugin_secrets: Optional[List[Dict[str, Any]]] = None) -> bool:
        """Initialize the secrets provider, load definitions, and validate required secrets."""
        plugin_secrets = plugin_secrets or []
        self.secrets_yaml_path = str(self.settings.secrets_yaml) if self.settings.secrets_yaml else ""
        self.cache_ttl = self.settings.secrets_cache_ttl

        self.client = self._resolve_client()
        self.sdk_available = not isinstance(self.client, LocalSecretsClient)

        if not self.client.init(self.settings):
            if self.sdk_available:
                self.logger.warning("External secrets client failed to initialize; falling back to local client")
                self.client = LocalSecretsClient()
                self.sdk_available = False
                if not self.client.init(self.settings):
                    self.logger.error("Local secrets client failed to initialize")
                    return False
            else:
                self.logger.error("Secrets client failed to initialize")
                return False

        self.secret_defs = self._collect_secret_defs(plugin_secrets)
        self._load_all_secrets()
        return self._validate_required()

    def _collect_secret_defs(self, plugin_secret_defs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        all_defs: List[Dict[str, Any]] = []

        if self.secrets_yaml_path:
            path = Path(self.secrets_yaml_path)
            if path.exists():
                try:
                    with open(path, "r", encoding="utf-8") as handle:
                        data = yaml.safe_load(handle) or {}
                    for secret in data.get("secrets", []) or []:
                        all_defs.append({
                            "name": secret["name"],
                            "description": secret.get("description", ""),
                            "level": secret.get("level", "optional"),
                            "default": secret.get("default"),
                            "source": "core",
                        })
                except Exception as exc:
                    self.logger.error("Failed to load core secrets YAML %s: %s", path, exc)
            else:
                self.logger.warning("Core secrets YAML not found: %s", path)

        for secret in plugin_secret_defs:
            if any(existing["name"] == secret["name"] for existing in all_defs):
                self.logger.warning("Duplicate secret definition skipped: %s", secret["name"])
                continue
            all_defs.append(secret)

        return all_defs

    def _load_all_secrets(self) -> None:
        for def_ in self.secret_defs:
            name = def_["name"]
            value, _source = self._resolve_secret_value(def_)
            self._set_cache(name, value)

    def _resolve_secret_value(self, def_: Dict[str, Any]) -> Tuple[str, str]:
        name = def_["name"]
        level = def_.get("level", "optional")
        default = def_.get("default")

        if self.client and self.client.is_available():
            secret_value = self.client.get_secret(name)
            if secret_value is not None:
                source = "external" if self.sdk_available else "config"
                return secret_value, source

        if level == "required":
            random_value = self._generate_random_secret()
            if self.client and self.client.is_available():
                self.client.set_secret(name, random_value)
            return random_value, "generated"

        if default is not None:
            return str(default), "default"

        return "", "default"

    @staticmethod
    def _generate_random_secret() -> str:
        return base64.urlsafe_b64encode(secrets.token_bytes(SECRET_TOKEN_BYTES)).decode("ascii")

    def _validate_required(self) -> bool:
        missing = [
            def_["name"]
            for def_ in self.secret_defs
            if def_.get("level") == "required" and not self._get_cache(def_["name"])
        ]
        if missing:
            self.logger.error("Missing required secrets: %s", missing)
            return False
        return True

    def _set_cache(self, name: str, value: str) -> None:
        self.secrets_cache[name] = (value, time.time())

    def _get_cache(self, name: str) -> Optional[str]:
        if name not in self.secrets_cache:
            return None
        value, timestamp = self.secrets_cache[name]
        if time.time() - timestamp > self.cache_ttl:
            return None
        return value

    def refresh_secret(self, name: str) -> Optional[str]:
        with self._refresh_lock:
            event = self._refresh_events.get(name)
            if event is not None:
                event.wait(timeout=REFRESH_WAIT_MAX_ITERATIONS * REFRESH_WAIT_INTERVAL)
                return self._get_cache(name)

            event = threading.Event()
            self._refresh_events[name] = event

        try:
            if self.client and self.client.is_available():
                new_value = self.client.get_secret(name)
                if new_value is not None:
                    self._set_cache(name, new_value)
                    return new_value
            return self._get_cache(name)
        finally:
            with self._refresh_lock:
                self._refresh_events.pop(name, None)
            event.set()

    def get_secret(self, name: str) -> str:
        value = self._get_cache(name)
        return value if value is not None else ""
