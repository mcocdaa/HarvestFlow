# @file backend/core/settings.py
# @brief Typed application configuration powered by pydantic-settings

from __future__ import annotations

import argparse
import logging
from pathlib import Path
from typing import Annotated, Any, Dict, List, Literal, Optional

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

from core.constants import DEFAULT_AUTO_APPROVE_THRESHOLD, ExportFormat, MAX_SCORE, MIN_SCORE

ROOT_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT_DIR / "backend"
DEFAULT_WATCH_INTERVAL_SECONDS = 30
SENSITIVE_FIELD_KEYWORDS = ("SECRET", "KEY", "PASSWORD", "TOKEN", "CREDENTIAL")


def _parse_csv_list(value: Any) -> List[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value, str):
        return [part.strip() for part in value.split(",") if part.strip()]
    raise ValueError(f"Expected comma-separated string or list, got {type(value).__name__}")


def _parse_bool_flag(value: str) -> bool:
    normalized = value.strip().lower()
    if normalized in ("true", "1", "yes", "on"):
        return True
    if normalized in ("false", "0", "no", "off"):
        return False
    raise argparse.ArgumentTypeError(f"Invalid boolean value: {value!r}")


class Settings(BaseSettings):
    """Typed HarvestFlow runtime configuration with strict validation bounds."""

    model_config = SettingsConfigDict(
        env_file=None,
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    host: str = "0.0.0.0"
    port: int = Field(default=3000, ge=1, le=65535)
    data_dir: Path = Path("./data")
    db_path: Path = Path("./data/db/harvestflow.db")
    plugins_dir: Optional[Path] = None
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    api_version: str = "v1"
    cors_origins: Annotated[List[str], NoDecode] = Field(default_factory=lambda: ["*"])
    harvestflow_api_key: str = ""

    secrets_yaml: Optional[Path] = None
    secrets_cache_ttl: int = Field(default=300, ge=1)

    watch_folders: Annotated[List[str], NoDecode] = Field(default_factory=list)
    watch_enabled: bool = False
    watch_interval_seconds: int = Field(default=DEFAULT_WATCH_INTERVAL_SECONDS, ge=1)

    curator_enabled: bool = True
    auto_approve_threshold: int = Field(
        default=DEFAULT_AUTO_APPROVE_THRESHOLD,
        ge=MIN_SCORE,
        le=MAX_SCORE,
    )

    export_default_format: ExportFormat = ExportFormat.SHAREGPT
    export_output_dir: Optional[Path] = None

    openclaw_agents_dir: Optional[str] = None

    infisical_client_id: str = ""
    infisical_client_secret: str = ""
    infisical_project_id: str = ""
    infisical_environment: str = "dev"
    infisical_host: str = "https://app.infisical.com"
    infisical_timeout: int = Field(default=10, ge=1)

    root_dir: Path = Field(default=ROOT_DIR)

    @field_validator("log_level", mode="before")
    @classmethod
    def _normalize_log_level(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip().upper()
        return value

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _parse_cors_origins(cls, value: Any) -> List[str]:
        origins = _parse_csv_list(value)
        return origins or ["*"]

    @field_validator("watch_folders", mode="before")
    @classmethod
    def _parse_watch_folders(cls, value: Any) -> List[str]:
        return _parse_csv_list(value)

    @field_validator("plugins_dir", "secrets_yaml", "export_output_dir", mode="before")
    @classmethod
    def _empty_str_to_none(cls, value: Any) -> Any:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @property
    def resolved_plugins_dir(self) -> Optional[Path]:
        if self.plugins_dir is None:
            return None
        path = Path(self.plugins_dir)
        if not path.is_absolute():
            path = self.root_dir / path
        return path.resolve()

    @property
    def resolved_export_output_dir(self) -> Path:
        if self.export_output_dir is not None:
            return Path(self.export_output_dir)
        return Path(self.data_dir) / "export"

    def configure_logging(self) -> None:
        logging.basicConfig(
            level=getattr(logging, self.log_level),
            format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        )

    def safe_dump_for_log(self) -> Dict[str, Any]:
        """Return a dictionary of settings with secret values masked."""
        masked: Dict[str, Any] = {}
        for key, value in self.model_dump(mode="json").items():
            if any(kw in key.upper() for kw in SENSITIVE_FIELD_KEYWORDS):
                masked[key] = "***" if value else ""
            else:
                masked[key] = value
        return masked

    @classmethod
    def from_env(
        cls,
        env_file: Optional[Path] = None,
        **overrides: Any,
    ) -> "Settings":
        """Build Settings from environment variables, optional .env file, and explicit overrides."""
        resolved_env_file = env_file if env_file is not None else (ROOT_DIR / ".env")
        if resolved_env_file and resolved_env_file.exists():
            return cls(_env_file=resolved_env_file, **overrides)
        return cls(**overrides)

    @classmethod
    def build_cli_parser(cls) -> argparse.ArgumentParser:
        parser = argparse.ArgumentParser(
            prog="HarvestFlow",
            description="HarvestFlow - Local-first AI Agent session collection, curation, and export",
        )
        parser.add_argument("--host", type=str, default=None, help="Bind host")
        parser.add_argument("--port", type=int, default=None, help="Bind port")
        parser.add_argument("--data-dir", type=Path, default=None, help="Local data directory")
        parser.add_argument("--db-path", type=Path, default=None, help="SQLite database path")
        parser.add_argument("--plugins-dir", type=Path, default=None, help="Plugins directory")
        parser.add_argument(
            "--log-level",
            type=str,
            default=None,
            choices=["DEBUG", "INFO", "WARNING", "ERROR"],
            help="Logging level",
        )
        parser.add_argument("--cors-origins", type=str, default=None, help="Comma-separated CORS origins")
        parser.add_argument("--watch-folders", type=str, default=None, help="Comma-separated watch directories")
        parser.add_argument(
            "--curator-enabled",
            type=_parse_bool_flag,
            default=None,
            help="Enable automatic curation (true/false)",
        )
        parser.add_argument(
            "--auto-approve-threshold",
            type=int,
            default=None,
            help=f"Auto-approval threshold ({MIN_SCORE}-{MAX_SCORE}, default: {DEFAULT_AUTO_APPROVE_THRESHOLD})",
        )
        parser.add_argument(
            "--export-default-format",
            type=str,
            default=None,
            choices=[f.value for f in ExportFormat],
            help="Default export format",
        )
        parser.add_argument("--export-output-dir", type=Path, default=None, help="Export output directory")
        parser.add_argument("--secrets-yaml", type=Path, default=None, help="Secrets definition YAML path")
        parser.add_argument("--cache-ttl", dest="secrets_cache_ttl", type=int, default=None, help="Secrets cache TTL")
        parser.add_argument("--infisical-client-id", type=str, default=None, help="Infisical Client ID")
        parser.add_argument("--infisical-client-secret", type=str, default=None, help="Infisical Client Secret")
        parser.add_argument("--infisical-project-id", type=str, default=None, help="Infisical Project ID")
        parser.add_argument("--infisical-environment", type=str, default=None, help="Infisical Environment")
        parser.add_argument("--infisical-host", type=str, default=None, help="Infisical Host")
        parser.add_argument("--infisical-timeout", type=int, default=None, help="Infisical Timeout (seconds)")
        return parser

    @classmethod
    def from_cli(
        cls,
        argv: Optional[List[str]] = None,
        env_file: Optional[Path] = None,
    ) -> "Settings":
        parser = cls.build_cli_parser()
        parsed = parser.parse_args(argv)
        overrides = {k: v for k, v in vars(parsed).items() if v is not None}
        return cls.from_env(env_file=env_file, **overrides)
