# @file backend/tests/api_tests/test_sessions_api.py
# @brief Session API route tests using isolated AppContainer + TestClient

import json

import pytest
from fastapi.testclient import TestClient

from core.settings import Settings
from main import create_app


@pytest.fixture
def client(tmp_path):
    plugins_dir = tmp_path / "plugins"
    plugins_dir.mkdir()
    settings = Settings(
        db_path=tmp_path / "test.db",
        data_dir=tmp_path / "data",
        plugins_dir=plugins_dir,
    )
    app = create_app(settings=settings, load_plugins=False)
    with TestClient(app) as c:
        yield c


@pytest.fixture
def make_session_file(tmp_path):
    def _make(session_id, role="user", content="hello"):
        path = tmp_path / f"{session_id}.json"
        path.write_text(
            json.dumps({
                "session_id": session_id,
                "messages": [{"role": role, "content": content}],
            }),
            encoding="utf-8",
        )
        return str(path)

    return _make


class TestSessionCRUD:
    def test_list_empty(self, client):
        resp = client.get("/api/v1/sessions")
        assert resp.status_code == 200
        assert resp.json()["sessions"] == []

    def test_import_and_get(self, client, make_session_file):
        path = make_session_file("api-test-001")
        resp = client.post("/api/v1/collector/import", params={"file_path": path})
        assert resp.status_code == 200
        assert resp.json()["session_id"] == "api-test-001"

        resp = client.get("/api/v1/sessions/api-test-001")
        assert resp.status_code == 200
        assert resp.json()["session"]["status"] == "raw"

    def test_import_missing_file(self, client):
        resp = client.post("/api/v1/collector/import", params={"file_path": "/nonexistent/x.json"})
        assert resp.status_code == 400
        assert resp.json()["detail"] == "Failed to import session"

    def test_import_requires_file_path(self, client):
        resp = client.post("/api/v1/collector/import")
        assert resp.status_code == 422

    def test_get_not_found(self, client):
        resp = client.get("/api/v1/sessions/nope")
        assert resp.status_code == 404
        assert resp.json()["detail"] == "Session not found"

    def test_update_status(self, client, make_session_file):
        path = make_session_file("api-test-002")
        client.post("/api/v1/collector/import", params={"file_path": path})
        resp = client.patch("/api/v1/sessions/api-test-002", json={"status": "curated"})
        assert resp.status_code == 200
        assert resp.json()["session"]["status"] == "curated"

        resp = client.get("/api/v1/reviewer/audit-logs", params={"session_id": "api-test-002"})
        assert resp.status_code == 200
        logs = resp.json()["logs"]
        assert any(log["action"] == "modify" and log["operator"] == "user" for log in logs)

    def test_update_invalid_transition_409(self, client, make_session_file):
        path = make_session_file("api-test-003")
        client.post("/api/v1/collector/import", params={"file_path": path})
        resp = client.patch("/api/v1/sessions/api-test-003", json={"status": "approved"})
        assert resp.status_code == 409
        assert resp.json()["detail"] == "Invalid status transition"

    def test_delete_removes_session(self, client, make_session_file):
        path = make_session_file("api-test-004")
        client.post("/api/v1/collector/import", params={"file_path": path})
        resp = client.delete("/api/v1/sessions/api-test-004")
        assert resp.status_code == 204

        resp = client.get("/api/v1/sessions/api-test-004")
        assert resp.status_code == 404

    def test_delete_not_found(self, client):
        resp = client.delete("/api/v1/sessions/nope")
        assert resp.status_code == 404

    def test_stats(self, client, make_session_file):
        path = make_session_file("api-test-005")
        client.post("/api/v1/collector/import", params={"file_path": path})
        resp = client.get("/api/v1/stats")
        assert resp.status_code == 200
        assert resp.json()["total_sessions"] == 1
        assert resp.json()["raw_sessions"] == 1

    def test_content_endpoint(self, client, make_session_file):
        path = make_session_file("api-test-006")
        client.post("/api/v1/collector/import", params={"file_path": path})
        resp = client.get("/api/v1/sessions/api-test-006/content")
        assert resp.status_code == 200
        assert resp.json()["content"]["session_id"] == "api-test-006"
