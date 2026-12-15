# @file backend/core/protocols.py
# @brief Typed extension protocols and explicit PluginRegistry

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable, Dict, List, Optional, Protocol, Tuple, runtime_checkable

if TYPE_CHECKING:
    from fastapi import FastAPI
    from core.secrets_manager import BaseSecretsClient
    from core.settings import Settings


@runtime_checkable
class SessionCollector(Protocol):
    """Typed protocol for external session collection and parsing plugins."""

    name: str

    def scan(self, folder_path: Optional[str] = None) -> List[str]:
        """Discover additional session files to collect."""
        ...

    def can_parse(self, file_path: str) -> bool:
        """Return True if this collector handles parsing the given file path."""
        ...

    def parse(self, file_path: str) -> Optional[Dict[str, Any]]:
        """Parse a session file into a HarvestFlow session dictionary."""
        ...


@runtime_checkable
class SessionScorer(Protocol):
    """Typed protocol for automated session quality scoring plugins."""

    name: str

    def score(self, content: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Evaluate session content and return at least {'score': int (1-5)} or None to fall back."""
        ...


@runtime_checkable
class SessionSanitizer(Protocol):
    """Typed protocol for session content sanitization plugins (e.g., PII redaction)."""

    name: str

    def sanitize(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Return a sanitized copy of parsed or persisted session data."""
        ...


@runtime_checkable
class ReviewExtension(Protocol):
    """Typed protocol for reviewer schema extensions and pre-review validation."""

    name: str

    def extra_fields(self) -> List[Dict[str, Any]]:
        """Return custom review form field schema definitions."""
        ...

    def validate_review(
        self,
        session: Optional[Dict[str, Any]],
        action: str,
        extras: Optional[Dict[str, Any]] = None,
    ) -> Optional[str]:
        """Return an error string to block a review action, or None to allow."""
        ...


SecretsClientFactory = Callable[["Settings"], Optional["BaseSecretsClient"]]
RouteRegistrar = Callable[["FastAPI"], None]


@dataclass(frozen=True)
class PluginContext:
    """Explicit dependency context passed to each plugin's register(registry, context) entrypoint."""

    plugin_key: str
    settings: "Settings"
    manifest: Dict[str, Any]
    config: Dict[str, Any]
    plugin_path: Path


class PluginRegistry:
    """Per-container typed registry for all HarvestFlow plugin capabilities."""

    def __init__(self) -> None:
        self._collectors: List[Tuple[int, str, SessionCollector]] = []
        self._scorers: List[Tuple[int, str, SessionScorer]] = []
        self._sanitizers: List[Tuple[int, str, SessionSanitizer]] = []
        self._review_extensions: List[Tuple[int, str, ReviewExtension]] = []
        self._secrets_clients: List[Tuple[int, str, SecretsClientFactory]] = []
        self._route_registrars: List[Tuple[int, str, RouteRegistrar]] = []

    def register_collector(
        self,
        plugin_key: str,
        collector: SessionCollector,
        *,
        priority: int = 100,
    ) -> None:
        if not isinstance(collector, SessionCollector):
            raise TypeError(f"{collector!r} does not implement SessionCollector protocol")
        self._collectors.append((priority, plugin_key, collector))
        self._collectors.sort(key=lambda item: item[0])

    def register_scorer(
        self,
        plugin_key: str,
        scorer: SessionScorer,
        *,
        priority: int = 100,
    ) -> None:
        if not isinstance(scorer, SessionScorer):
            raise TypeError(f"{scorer!r} does not implement SessionScorer protocol")
        self._scorers.append((priority, plugin_key, scorer))
        self._scorers.sort(key=lambda item: item[0])

    def register_sanitizer(
        self,
        plugin_key: str,
        sanitizer: SessionSanitizer,
        *,
        priority: int = 100,
    ) -> None:
        if not isinstance(sanitizer, SessionSanitizer):
            raise TypeError(f"{sanitizer!r} does not implement SessionSanitizer protocol")
        self._sanitizers.append((priority, plugin_key, sanitizer))
        self._sanitizers.sort(key=lambda item: item[0])

    def register_review_extension(
        self,
        plugin_key: str,
        extension: ReviewExtension,
        *,
        priority: int = 100,
    ) -> None:
        if not isinstance(extension, ReviewExtension):
            raise TypeError(f"{extension!r} does not implement ReviewExtension protocol")
        self._review_extensions.append((priority, plugin_key, extension))
        self._review_extensions.sort(key=lambda item: item[0])

    def register_secrets_client(
        self,
        plugin_key: str,
        factory: SecretsClientFactory,
        *,
        priority: int = 100,
    ) -> None:
        if not callable(factory):
            raise TypeError("Secrets client factory must be callable")
        self._secrets_clients.append((priority, plugin_key, factory))
        self._secrets_clients.sort(key=lambda item: item[0])

    def register_routes(
        self,
        plugin_key: str,
        registrar: RouteRegistrar,
        *,
        priority: int = 100,
    ) -> None:
        if not callable(registrar):
            raise TypeError("Route registrar must be callable")
        self._route_registrars.append((priority, plugin_key, registrar))
        self._route_registrars.sort(key=lambda item: item[0])

    def unregister(self, plugin_key: str) -> None:
        """Remove all typed extensions registered under plugin_key."""
        self._collectors = [item for item in self._collectors if item[1] != plugin_key]
        self._scorers = [item for item in self._scorers if item[1] != plugin_key]
        self._sanitizers = [item for item in self._sanitizers if item[1] != plugin_key]
        self._review_extensions = [item for item in self._review_extensions if item[1] != plugin_key]
        self._secrets_clients = [item for item in self._secrets_clients if item[1] != plugin_key]
        self._route_registrars = [item for item in self._route_registrars if item[1] != plugin_key]

    def clear(self) -> None:
        self._collectors.clear()
        self._scorers.clear()
        self._sanitizers.clear()
        self._review_extensions.clear()
        self._secrets_clients.clear()
        self._route_registrars.clear()

    @property
    def collectors(self) -> List[SessionCollector]:
        return [item[2] for item in self._collectors]

    @property
    def scorers(self) -> List[SessionScorer]:
        return [item[2] for item in self._scorers]

    @property
    def sanitizers(self) -> List[SessionSanitizer]:
        return [item[2] for item in self._sanitizers]

    @property
    def review_extensions(self) -> List[ReviewExtension]:
        return [item[2] for item in self._review_extensions]

    @property
    def secrets_client_factories(self) -> List[SecretsClientFactory]:
        return [item[2] for item in self._secrets_clients]

    @property
    def route_registrars(self) -> List[RouteRegistrar]:
        return [item[2] for item in self._route_registrars]
