# @file backend/tests/core_tests/test_auth.py
# @brief API authentication unit and FastAPI dependency tests

import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from fastapi.testclient import TestClient

from core.auth import verify_api_key
from core.settings import Settings
from main import create_app


class TestVerifyApiKey:
    def test_auth_disabled_when_key_empty(self):
        assert verify_api_key("", None) is None

    def test_auth_rejects_missing_token(self):
        with pytest.raises(HTTPException) as exc_info:
            verify_api_key("test-secret", None)
        assert exc_info.value.status_code == 401
        assert "Invalid or missing API key" in exc_info.value.detail

    def test_auth_rejects_wrong_key(self):
        creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials="wrong-key")
        with pytest.raises(HTTPException) as exc_info:
            verify_api_key("test-secret", creds)
        assert exc_info.value.status_code == 401

    def test_auth_accepts_correct_key(self):
        creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials="test-secret")
        assert verify_api_key("test-secret", creds) is None

    def test_app_dependency_enforces_container_api_key(self, tmp_path):
        settings = Settings(
            db_path=tmp_path / "auth.db",
            data_dir=tmp_path / "data",
            plugins_dir=None,
            harvestflow_api_key="top-secret",
        )
        app = create_app(settings=settings, load_plugins=False)
        with TestClient(app) as client:
            assert client.get("/health").status_code == 200
            assert client.get("/api/v1/stats").status_code == 401
            assert client.get("/api/v1/stats", headers={"Authorization": "Bearer wrong"}).status_code == 401
            assert client.get("/api/v1/stats", headers={"Authorization": "Bearer top-secret"}).status_code == 200
