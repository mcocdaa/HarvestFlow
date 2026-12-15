# @file backend/tests/api_tests/test_managers_api.py
# @brief Curator/Reviewer/Collector/Exporter/Plugins API route tests via isolated AppContainer

import io
import json
import zipfile

import pytest
import yaml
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


@pytest.fixture
def import_session(client, make_session_file):
    def _import(session_id, role="user", content="hello"):
        client.post(
            "/api/v1/collector/import",
            params={"file_path": make_session_file(session_id, role, content)},
        )

    return _import


class TestCuratorAPI:
    def test_evaluate_not_found(self, client):
        resp = client.post("/api/v1/curator/evaluate/nope")
        assert resp.status_code == 404
        assert resp.json()["detail"] == "session not found"

    def test_evaluate_and_status(self, client, import_session):
        import_session("cur-001")
        resp = client.post("/api/v1/curator/evaluate/cur-001")
        assert resp.status_code == 200
        assert resp.json()["success"] is True
        assert resp.json()["session_id"] == "cur-001"

        resp = client.get("/api/v1/curator/status")
        assert resp.status_code == 200
        body = resp.json()
        assert body["enabled"] is True
        assert body["auto_approve_threshold"] == 5
        assert body["score_min"] == 1
        assert body["score_max"] == 5

    def test_evaluate_all(self, client, import_session):
        import_session("cur-002")
        import_session("cur-003")
        resp = client.post("/api/v1/curator/evaluate-all")
        assert resp.status_code == 200
        assert resp.json()["total"] == 2
        assert resp.json()["low_value"] == 2

    def test_reject_evaluate_not_raw(self, client, import_session):
        import_session("cur-004")
        client.post("/api/v1/curator/evaluate/cur-004")
        resp = client.post("/api/v1/curator/evaluate/cur-004")
        assert resp.status_code == 409
        assert resp.json()["detail"] == "session is not in raw status"


class TestReviewerAPI:
    def test_approve_missing_session_404(self, client):
        resp = client.post("/api/v1/reviewer/approve/nope")
        assert resp.status_code == 404
        assert resp.json()["detail"] == "session not found"

    def test_reject_missing_session_404(self, client):
        resp = client.post("/api/v1/reviewer/reject/nope")
        assert resp.status_code == 404
        assert resp.json()["detail"] == "session not found"

    def test_pending_flow(self, client, import_session):
        import_session("rev-001")
        client.post("/api/v1/curator/evaluate/rev-001")

        resp = client.get("/api/v1/reviewer/pending")
        assert resp.status_code == 200
        assert resp.json()["sessions"][0]["session_id"] == "rev-001"

    def test_approve_and_audit_log(self, client, import_session):
        import_session("rev-002")
        client.post("/api/v1/curator/evaluate/rev-002")

        resp = client.post("/api/v1/reviewer/approve/rev-002", params={"score": 4})
        assert resp.status_code == 200
        assert resp.json()["session"]["status"] == "approved"
        assert resp.json()["session"]["quality_manual_score"] == 4

        resp = client.get("/api/v1/reviewer/audit-logs")
        logs = resp.json()["logs"]
        assert logs[0]["session_id"] == "rev-002"
        assert logs[0]["action"] == "approve"

    def test_reject(self, client, import_session):
        import_session("rev-003")
        client.post("/api/v1/curator/evaluate/rev-003")

        resp = client.post("/api/v1/reviewer/reject/rev-003")
        assert resp.status_code == 200
        assert resp.json()["session"]["status"] == "rejected"

    def test_batch_approve(self, client, import_session):
        import_session("rev-004")
        import_session("rev-005")
        client.post("/api/v1/curator/evaluate/rev-004")
        client.post("/api/v1/curator/evaluate/rev-005")

        resp = client.post(
            "/api/v1/reviewer/batch-approve",
            json=["rev-004", "rev-005"],
        )
        assert resp.status_code == 200
        assert resp.json()["success"] == 2

    def test_extra_fields_from_typed_review_extension(self, client):
        class CustomReviewExt:
            name = "custom-review"

            def extra_fields(self):
                return [{"name": "use_case", "label": "使用场景", "type": "text"}]

            def validate_review(self, session, action, extras=None):
                return None

        client.app.state.container.registry.register_review_extension("reviewers/custom", CustomReviewExt())
        resp = client.get("/api/v1/reviewer/extra-fields")
        assert resp.status_code == 200
        assert resp.json()["fields"] == [{"name": "use_case", "label": "使用场景", "type": "text"}]

    def test_review_validation_extension_blocks(self, client, import_session):
        class BlockingReviewExt:
            name = "blocking-review"

            def extra_fields(self):
                return []

            def validate_review(self, session, action, extras=None):
                return "插件校验失败"

        client.app.state.container.registry.register_review_extension("reviewers/blocking", BlockingReviewExt())
        import_session("rev-block")
        client.post("/api/v1/curator/evaluate/rev-block")

        resp = client.post("/api/v1/reviewer/approve/rev-block")
        assert resp.status_code == 400
        assert resp.json()["detail"] == "插件校验失败"

    def test_review_extras_persisted(self, client, tmp_path):
        session_id = "rev-ext"
        session_file = tmp_path / f"{session_id}.json"
        session_file.write_text(
            json.dumps({
                "session_id": session_id,
                "messages": [
                    {"role": "user", "content": "hi"},
                    {"role": "assistant", "content": "yo"},
                ],
            }),
            encoding="utf-8",
        )
        client.post("/api/v1/collector/import", params={"file_path": str(session_file)})
        client.post(f"/api/v1/curator/evaluate/{session_id}")

        resp = client.post(
            f"/api/v1/reviewer/approve/{session_id}",
            json={"extras": {"use_case": "coding", "data_quality": "优秀"}},
        )
        assert resp.status_code == 200
        assert resp.json()["session"]["review_meta"] == {"use_case": "coding", "data_quality": "优秀"}


class TestCollectorWatchAPI:
    def test_watch_state_shape(self, client):
        resp = client.get("/api/v1/collector/watch-state")
        assert resp.status_code == 200
        body = resp.json()
        assert {"enabled", "running", "interval", "folders", "last_runs"} <= set(body.keys())

    def test_watch_start_stop(self, client):
        resp = client.post("/api/v1/collector/watch-start")
        assert resp.status_code == 200
        assert resp.json()["enabled"] is True
        assert resp.json()["running"] is True

        resp = client.post("/api/v1/collector/watch-stop")
        assert resp.status_code == 200
        assert resp.json()["enabled"] is False
        assert resp.json()["running"] is False

    def test_watch_run_imports_folder(self, client, tmp_path):
        folder = tmp_path / "inbox"
        folder.mkdir()
        (folder / "auto-1.json").write_text(
            json.dumps({
                "session_id": "auto-1",
                "messages": [{"role": "user", "content": "hi"}],
            }),
            encoding="utf-8",
        )
        client.post("/api/v1/collector/watch-folder", params={"folder_path": str(folder)})

        resp = client.post("/api/v1/collector/watch-run")
        assert resp.status_code == 200
        first = resp.json()["results"][str(folder)]
        assert first["imported"] == 1

        resp = client.post("/api/v1/collector/watch-run")
        second = resp.json()["results"][str(folder)]
        assert second["skipped"] == 1


class TestExporterAPI:
    def test_formats(self, client):
        resp = client.get("/api/v1/exporter/formats")
        assert resp.status_code == 200
        assert resp.json()["formats"] == ["sharegpt", "alpaca"]

        resp_all = client.get("/api/v1/exporter/formats", params={"all": True})
        assert resp_all.status_code == 200
        assert resp_all.json()["formats"] == ["sharegpt", "alpaca", "openai", "dpo"]

    def test_export_without_data(self, client):
        resp = client.post("/api/v1/exporter/export", json={})
        assert resp.status_code == 400

    def test_export_and_history(self, client, import_session):
        import_session("exp-001")
        client.post("/api/v1/curator/evaluate/exp-001")
        client.post("/api/v1/reviewer/approve/exp-001")

        resp = client.post("/api/v1/exporter/export", json={"format": "sharegpt"})
        assert resp.status_code == 200
        assert resp.json()["record_count"] == 1

        resp = client.get("/api/v1/exporter/history")
        assert resp.status_code == 200
        assert resp.json()["exports"][0]["export_format"] == "sharegpt"

    def test_download_export(self, client, import_session, tmp_path):
        client.app.state.container.exporter.output_dir = str(tmp_path)
        import_session("dl-001")
        client.post("/api/v1/curator/evaluate/dl-001")
        client.post("/api/v1/reviewer/approve/dl-001")
        export_resp = client.post("/api/v1/exporter/export", json={"format": "sharegpt"})
        filename = export_resp.json()["filename"]

        resp = client.get("/api/v1/exporter/download", params={"filename": filename})
        assert resp.status_code == 200
        assert "attachment" in resp.headers["content-disposition"]
        assert resp.content

    def test_download_export_rejects_traversal(self, client, tmp_path):
        client.app.state.container.exporter.output_dir = str(tmp_path)
        resp = client.get("/api/v1/exporter/download", params={"filename": "../app.db"})
        assert resp.status_code == 400

    def test_download_export_missing(self, client, tmp_path):
        client.app.state.container.exporter.output_dir = str(tmp_path)
        resp = client.get("/api/v1/exporter/download", params={"filename": "none.jsonl"})
        assert resp.status_code == 404

    def test_download_export_zip(self, client, import_session, tmp_path):
        client.app.state.container.exporter.output_dir = str(tmp_path)
        import_session("zip-001")
        client.post("/api/v1/curator/evaluate/zip-001")
        client.post("/api/v1/reviewer/approve/zip-001")
        export_resp = client.post("/api/v1/exporter/export", json={"format": "alpaca"})
        filename = export_resp.json()["filename"]

        resp = client.post("/api/v1/exporter/download-zip", json={"filenames": [filename]})
        assert resp.status_code == 200
        assert resp.headers["content-type"] == "application/zip"
        with zipfile.ZipFile(io.BytesIO(resp.content)) as archive:
            assert archive.namelist() == [filename]

    def test_download_export_zip_empty(self, client):
        resp = client.post("/api/v1/exporter/download-zip", json={"filenames": []})
        assert resp.status_code == 400


class TestPluginsAPI:
    def test_list_empty(self, client):
        resp = client.get("/api/v1/plugins")
        assert resp.status_code == 200
        assert resp.json()["plugins"] == []

    def test_enable_unknown_404(self, client):
        resp = client.post("/api/v1/plugins/enable", params={"key": "unknown/plugin"})
        assert resp.status_code == 404
        assert resp.json()["detail"] == "Plugin not found"

    def test_disable_unknown_404(self, client):
        resp = client.post("/api/v1/plugins/disable", params={"key": "unknown/plugin"})
        assert resp.status_code == 404
        assert resp.json()["detail"] == "Plugin not found"

    def test_enable_persist_failure_400(self, client, monkeypatch):
        pm = client.app.state.container.plugins
        pm.plugins["reviewers/example"] = {
            "enabled": False,
            "path": "",
            "name": "example",
            "type": "reviewer",
            "manifest": {},
        }
        monkeypatch.setattr(pm, "_set_enabled_in_yaml", lambda key, enabled: False)

        resp = client.post("/api/v1/plugins/enable", params={"key": "reviewers/example"})
        assert resp.status_code == 400
        assert "read-only" in resp.json()["detail"]

    def test_toggle_structured_yaml_with_sibling_fields(self, client, tmp_path):
        pm = client.app.state.container.plugins
        plugins_dir = tmp_path / "plugins"
        plugin_dir = plugins_dir / "collectors" / "demo"
        plugin_dir.mkdir(parents=True)
        (plugin_dir / "plugin.yaml").write_text(
            'name: "Demo Collector"\ntype: "collector"\nversion: "1.0.0"\n',
            encoding="utf-8",
        )
        (plugin_dir / "__init__.py").write_text(
            "def register(registry, context):\n    pass\n",
            encoding="utf-8",
        )
        registry = plugins_dir / "plugins.yaml"
        registry.write_text(
            "plugins:\n"
            "  collectors/demo:\n"
            "    path: collectors/demo\n"
            "    enabled: true\n",
            encoding="utf-8",
        )
        pm.discover()

        resp = client.post("/api/v1/plugins/disable", params={"key": "collectors/demo"})
        assert resp.status_code == 200
        parsed = yaml.safe_load(registry.read_text(encoding="utf-8"))
        assert parsed["plugins"]["collectors/demo"]["enabled"] is False
        assert parsed["plugins"]["collectors/demo"]["path"] == "collectors/demo"

        resp = client.post("/api/v1/plugins/enable", params={"key": "collectors/demo"})
        assert resp.status_code == 200
        parsed = yaml.safe_load(registry.read_text(encoding="utf-8"))
        assert parsed["plugins"]["collectors/demo"]["enabled"] is True
