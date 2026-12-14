# @file backend/managers/base.py
# @brief Base class for business managers

from __future__ import annotations

import logging
from typing import Dict


class BaseManager:
    """Base class providing a named logger and uniform error result builder."""

    def __init__(self) -> None:
        self.logger = logging.getLogger(type(self).__name__)

    @staticmethod
    def error_result(session_id: str, error: str) -> Dict[str, str]:
        return {"session_id": session_id, "error": error}
