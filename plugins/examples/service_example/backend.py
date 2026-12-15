# @file plugins/examples/service_example/backend.py
# @brief Example service plugin demonstrating route registration

from __future__ import annotations

import logging
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)


class ExampleService:
    name = "service-example"
    description = "Example service plugin demonstrating typed route registration"

    def __init__(self, config: Optional[Dict[str, Any]] = None) -> None:
        self.config = config or {}

    def register_routes(self, app: Any) -> None:
        logger.debug("[ExampleService] Route registrar invoked for %s", getattr(app, "title", app))
