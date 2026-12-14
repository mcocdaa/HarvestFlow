# @file backend/core/auth.py
# @brief API authentication via Bearer token backed by AppContainer Settings

from __future__ import annotations

import hmac
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from core.dependencies import get_settings
from core.settings import Settings

bearer_scheme = HTTPBearer(auto_error=False)


def verify_api_key(
    expected_key: str,
    credentials: Optional[HTTPAuthorizationCredentials],
) -> None:
    """Validate Bearer token against expected_key (disabled when expected_key is empty)."""
    if not expected_key:
        return
    if credentials is None or not hmac.compare_digest(
        str(credentials.credentials).encode("utf-8"),
        str(expected_key).encode("utf-8"),
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key",
            headers={"WWW-Authenticate": "Bearer"},
        )


async def require_api_key(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    settings: Settings = Depends(get_settings),
) -> None:
    """FastAPI dependency validating Bearer token from app.state.container.settings."""
    verify_api_key(settings.harvestflow_api_key, credentials)
