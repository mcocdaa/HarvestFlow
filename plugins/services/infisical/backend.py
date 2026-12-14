# @file plugins/services/infisical/backend.py
# @brief Infisical SDK secrets client implementing BaseSecretsClient

from __future__ import annotations

import logging
import threading
from typing import Optional

from core.secrets_manager import BaseSecretsClient
from core.settings import Settings

logger = logging.getLogger(__name__)

DEFAULT_ENVIRONMENT = "dev"
DEFAULT_HOST = "https://app.infisical.com"
DEFAULT_CACHE_TTL = 300
DEFAULT_TIMEOUT = 10


class InfisicalSDKClient(BaseSecretsClient):
    """Secrets client backed by Infisical SDK."""

    def __init__(self) -> None:
        self.client_id: str = ""
        self.client_secret: str = ""
        self.project_id: str = ""
        self.environment: str = DEFAULT_ENVIRONMENT
        self.host: str = DEFAULT_HOST
        self.cache_ttl: int = DEFAULT_CACHE_TTL
        self.timeout: int = DEFAULT_TIMEOUT
        self._client = None
        self._connected = False

    @staticmethod
    def is_configured(settings: Optional[Settings] = None) -> bool:
        if settings is None:
            return False
        return bool(
            settings.infisical_client_id
            and settings.infisical_client_secret
            and settings.infisical_project_id
        )

    def init(self, settings: Settings) -> bool:
        self.client_id = settings.infisical_client_id
        self.client_secret = settings.infisical_client_secret
        self.project_id = settings.infisical_project_id
        self.environment = settings.infisical_environment or DEFAULT_ENVIRONMENT
        self.host = settings.infisical_host or DEFAULT_HOST
        self.timeout = settings.infisical_timeout or DEFAULT_TIMEOUT
        self.cache_ttl = settings.secrets_cache_ttl or DEFAULT_CACHE_TTL

        if not self.is_configured(settings):
            logger.info("Infisical SDK: client_id/client_secret/project_id not configured")
            return False

        result = [False]
        error: list[Optional[Exception]] = [None]

        def try_connect() -> None:
            try:
                from infisical_sdk import InfisicalSDKClient as SDKClient

                self._client = SDKClient(host=self.host, cache_ttl=self.cache_ttl)
                self._client.auth.universal_auth.login(
                    client_id=self.client_id,
                    client_secret=self.client_secret,
                )
                result[0] = True
            except Exception as exc:
                error[0] = exc

        thread = threading.Thread(target=try_connect, daemon=True)
        thread.start()
        thread.join(timeout=self.timeout)

        if thread.is_alive():
            logger.warning("Infisical SDK connection timed out (%ss)", self.timeout)
            return False
        if error[0] is not None:
            logger.warning("Infisical SDK connection failed: %s", error[0])
            return False
        if result[0]:
            self._connected = True
            logger.info("Infisical SDK connected (project=%s, env=%s)", self.project_id, self.environment)
            return True
        return False

    def get_secret(self, name: str) -> Optional[str]:
        if not self._connected or not self._client:
            return None
        try:
            secret = self._client.secrets.get_secret_by_name(
                secret_name=name,
                project_id=self.project_id,
                environment_slug=self.environment,
                secret_path="/",
            )
            return secret.secret_value if secret else None
        except Exception:
            return None

    def set_secret(self, name: str, value: str) -> bool:
        if not self._connected or not self._client:
            return False
        try:
            self._client.secrets.create_secret(
                secret_name=name,
                secret_value=value,
                project_id=self.project_id,
                environment_slug=self.environment,
                secret_path="/",
            )
            return True
        except Exception:
            try:
                self._client.secrets.update_secret(
                    secret_name=name,
                    secret_value=value,
                    project_id=self.project_id,
                    environment_slug=self.environment,
                    secret_path="/",
                )
                return True
            except Exception:
                return False

    def is_available(self) -> bool:
        return self._connected
