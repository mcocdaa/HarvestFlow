# @file backend/tests/test_contracts_and_guards.py
# @brief Machine guards: AppContainer isolation, strict score/status contracts, architecture boundaries, and host-path hygiene

from __future__ import annotations

import ast
import json
import re
import subprocess
import types
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from core.constants import DEFAULT_AUTO_APPROVE_THRESHOLD, MAX_SCORE, MIN_SCORE, SessionStatus
from core.container import AppContainer
from core.protocols import PluginRegistry
from core.settings import Settings
from main import create_app

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = PROJECT_ROOT / "backend"


class TestAppContainerIsolation:
    def test_two_containers_have_completely_isolated_state(self, tmp_path):
        settings_a = Settings(
            data_dir=tmp_path / "a" / "data",
            db_path=tmp_path / "a" / "a.db",
            plugins_dir=None,
            harvestflow_api_key="key-a",
            auto_approve_threshold=5,
        )
        settings_b = Settings(
            data_dir=tmp_path / "b" / "data",
            db_path=tmp_path / "b" / "b.db",
            plugins_dir=None,
            harvestflow_api_key="key-b",
            auto_approve_threshold=4,
        )

        with AppContainer.from_settings(settings_a, load_plugins=False) as container_a, AppContainer.from_settings(
            settings_b, load_plugins=False
        ) as container_b:
            container_a.sessions.create_session({"session_id": "only-in-a", "status": "raw"})
            assert container_a.sessions.get_session("only-in-a") is not None
            assert container_b.sessions.get_session("only-in-a") is None

            class DummyScorer:
                name = "dummy-a"

                def score(self, content):
                    return {"score": 3}

            container_a.registry.register_scorer("curators/dummy", DummyScorer())
            assert len(container_a.registry.scorers) == 1
            assert len(container_b.registry.scorers) == 0

            app_a = create_app(container=container_a)
            app_b = create_app(container=container_b)
            with TestClient(app_a) as client_a, TestClient(app_b) as client_b:
                assert client_a.get("/api/v1/stats", headers={"Authorization": "Bearer key-a"}).status_code == 200
                assert client_a.get("/api/v1/stats", headers={"Authorization": "Bearer key-b"}).status_code == 401
                assert client_b.get("/api/v1/curator/status", headers={"Authorization": "Bearer key-b"}).json()[
                    "auto_approve_threshold"
                ] == 4
                assert client_a.get("/api/v1/curator/status", headers={"Authorization": "Bearer key-a"}).json()[
                    "auto_approve_threshold"
                ] == 5

    def test_no_legacy_module_level_singletons_exported(self):
        import core
        import core.database_manager as db_mod
        import core.plugin_manager as pm_mod
        import core.secrets_manager as sec_mod
        import managers
        import managers.collector_manager as col_mod
        import managers.curator_manager as cur_mod
        import managers.exporter_manager as exp_mod
        import managers.reviewer_manager as rev_mod
        import managers.session_manager as sess_mod

        for removed_name in (
            "hook_manager",
            "setting_manager",
            "plugin_manager",
            "secrets_manager",
            "database_manager",
        ):
            attr = getattr(core, removed_name, None)
            assert attr is None or isinstance(attr, types.ModuleType), (
                f"core still exports mutable singleton {removed_name}: {attr!r}"
            )

        assert not hasattr(pm_mod, "plugin_manager")
        assert not hasattr(sec_mod, "secrets_manager")
        assert not hasattr(db_mod, "database_manager")

        for mod, removed_name in (
            (sess_mod, "session_manager"),
            (col_mod, "collector_manager"),
            (cur_mod, "curator_manager"),
            (rev_mod, "reviewer_manager"),
            (exp_mod, "exporter_manager"),
        ):
            attr = getattr(managers, removed_name, None)
            assert attr is None or isinstance(attr, types.ModuleType), (
                f"managers still exports mutable singleton {removed_name}: {attr!r}"
            )
            assert not hasattr(mod, removed_name), f"{mod.__name__} still defines mutable singleton {removed_name}"

    def test_real_plugins_end_to_end_collect_sanitize_and_curate(self, tmp_path):
        agents_dir = tmp_path / "agents"
        sessions_dir = agents_dir / "req_analyst" / "sessions"
        sessions_dir.mkdir(parents=True)
        jsonl_file = sessions_dir / "real-e2e.jsonl"
        records = [
            {"type": "session", "version": 3, "id": "real-e2e-1"},
            {"type": "message", "message": {"role": "user", "content": [{"type": "text", "text": "Fix bug, key sk-1234567890abcdef1234567890abcdef"}]}},
            {"type": "message", "message": {"role": "assistant", "content": [{"type": "tool_use", "name": "read_file"}]}},
            {"type": "message", "message": {"role": "user", "content": [{"type": "tool_result", "content": "def handle_error(): return True"}]}},
            {"type": "message", "message": {"role": "assistant", "content": [{"type": "text", "text": "Patched:\n```python\nprint('ok')\n```"}]}},
            {"type": "message", "message": {"role": "user", "content": [{"type": "text", "text": "Thanks!"}]}},
        ]
        jsonl_file.write_text("\n".join(json.dumps(r) for r in records), encoding="utf-8")

        settings = Settings(
            data_dir=tmp_path / "data",
            db_path=tmp_path / "e2e.db",
            plugins_dir=PROJECT_ROOT / "plugins",
            openclaw_agents_dir=str(agents_dir),
            root_dir=PROJECT_ROOT,
        )
        app = create_app(settings=settings, load_plugins=True)
        with TestClient(app) as client:
            import_resp = client.post("/api/v1/collector/import-all")
            assert import_resp.status_code == 200
            assert import_resp.json()["imported"] == 1

            detail = client.get("/api/v1/sessions/real-e2e-1").json()["session"]
            user_text = detail["content"]["messages"][0]["content"]
            assert "sk-[REDACTED_API_KEY]" in user_text
            assert "1234567890abcdef" not in user_text

            # Score is 4 (base 2 + tool_call_success 1 + explicit_output 1); default threshold=5 -> stays curated!
            eval_resp = client.post("/api/v1/curator/evaluate/real-e2e-1")
            assert eval_resp.status_code == 200
            body = eval_resp.json()
            assert body["score"] == 4
            assert body["auto_approved"] is False
            assert client.get("/api/v1/sessions/real-e2e-1").json()["session"]["status"] == "curated"


class TestSettingsAndAutoApproveBounds:
    def test_default_auto_approve_threshold_is_strict_5(self):
        settings = Settings()
        assert settings.auto_approve_threshold == DEFAULT_AUTO_APPROVE_THRESHOLD == 5

    @pytest.mark.parametrize("bad_value", [0, -1, 6, 90])
    def test_settings_rejects_out_of_bounds_threshold(self, bad_value):
        with pytest.raises(ValidationError):
            Settings(auto_approve_threshold=bad_value)

    def test_settings_parses_csv_and_masks_secrets(self):
        settings = Settings(
            cors_origins="http://localhost:5173, https://app.example.com",
            watch_folders="/a, /b",
            harvestflow_api_key="super-secret-value",
        )
        assert settings.cors_origins == ["http://localhost:5173", "https://app.example.com"]
        assert settings.watch_folders == ["/a", "/b"]
        dumped = settings.safe_dump_for_log()
        assert dumped["harvestflow_api_key"] == "***"
        assert "super-secret-value" not in str(dumped)

    def test_plugin_registry_rejects_untyped_objects(self):
        registry = PluginRegistry()
        with pytest.raises(TypeError):
            registry.register_collector("bad", object())
        with pytest.raises(TypeError):
            registry.register_scorer("bad", object())
        with pytest.raises(TypeError):
            registry.register_sanitizer("bad", object())
        with pytest.raises(TypeError):
            registry.register_review_extension("bad", object())


class TestOpenApiAndContractAlignment:
    def test_openapi_declares_curated_status_and_1_to_5_score_bounds(self, tmp_path):
        settings = Settings(db_path=tmp_path / "contract.db", data_dir=tmp_path / "data", plugins_dir=None)
        app = create_app(settings=settings, load_plugins=False)
        schema = app.openapi()

        status_schema = schema["components"]["schemas"]["SessionStatus"]
        assert status_schema["enum"] == [s.value for s in SessionStatus]
        assert "curated" in status_schema["enum"]

        session_update = schema["components"]["schemas"]["SessionUpdate"]["properties"]
        for field_name in ("quality_auto_score", "quality_manual_score"):
            any_of = session_update[field_name]["anyOf"]
            int_branch = next(item for item in any_of if item.get("type") == "integer")
            assert int_branch["minimum"] == MIN_SCORE == 1
            assert int_branch["maximum"] == MAX_SCORE == 5

        with TestClient(app) as client:
            assert client.get("/api/v1/sessions", params={"status": "curated"}).status_code == 200
            assert client.get("/api/v1/sessions", params={"status": "invalid_status"}).status_code == 422
            assert client.post("/api/v1/reviewer/approve/any", params={"score": 90}).status_code == 422
            assert client.post("/api/v1/reviewer/approve/any", params={"score": 0}).status_code == 422

    def test_openclaw_submodule_docs_and_types_match_backend_contract(self):
        submodule = PROJECT_ROOT / "plugins" / "plugin-openclaw-to-harvestflow"
        skill_path = submodule / "skills" / "harvestflow" / "SKILL.md"
        if not skill_path.exists():
            pytest.skip("OpenClaw submodule not initialized")

        skill_text = skill_path.read_text(encoding="utf-8")
        for status in SessionStatus:
            assert f"`{status.value}`" in skill_text
        assert "1-5" in skill_text
        assert "0-100" not in skill_text


class TestArchitectureAndHygieneGuards:
    def test_core_managers_api_never_import_plugins_or_removed_modules(self):
        forbidden_roots = {"plugins", "core.hook_manager", "core.setting_manager", "core.router_loader"}
        violations = []

        for subdir in ("core", "managers", "api"):
            for py_file in (BACKEND_DIR / subdir).rglob("*.py"):
                tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
                for node in ast.walk(tree):
                    if isinstance(node, ast.Import):
                        for alias in node.names:
                            if any(alias.name == f or alias.name.startswith(f + ".") for f in forbidden_roots):
                                violations.append(f"{py_file.relative_to(PROJECT_ROOT)} imports {alias.name}")
                    elif isinstance(node, ast.ImportFrom) and node.module:
                        if any(node.module == f or node.module.startswith(f + ".") for f in forbidden_roots):
                            violations.append(f"{py_file.relative_to(PROJECT_ROOT)} imports from {node.module}")

        assert violations == [], f"Architecture boundary violations: {violations}"

    def test_no_machine_local_host_paths_or_mirror_urls_in_tracked_files(self):
        # Split literals so raw grep scans do not trigger on this guard file itself.
        host_pattern = re.compile(
            "/" + "home" + "/mcocdaa"
            + "|" + "/" + "Users" + "/"
            + "|" + "C:" + r"\\" + "Users" + r"\\"
            + "|" + "C:/" + "Users" + "/"
        )
        mirror_pattern = re.compile(
            "pypi\\.tuna\\." + "tsinghua" + "\\.edu\\.cn"
            + "|" + "registry\\." + "npmmirror" + "\\.com"
        )

        git_files = subprocess.check_output(
            ["git", "ls-files"],
            cwd=PROJECT_ROOT,
            text=True,
        ).splitlines()

        path_hits = []
        mirror_hits = []
        for rel_path in git_files:
            full_path = PROJECT_ROOT / rel_path
            if not full_path.is_file():
                continue
            if full_path.suffix.lower() in {".png", ".gif", ".jpg", ".jpeg", ".ico", ".woff", ".woff2", ".pdf"}:
                continue
            try:
                text = full_path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            if host_pattern.search(text):
                path_hits.append(rel_path)
            if rel_path.endswith(("uv.lock", "pyproject.toml", "package-lock.json")) and mirror_pattern.search(text):
                mirror_hits.append(rel_path)

        assert path_hits == [], f"Machine-local host paths found in tracked files: {path_hits}"
        assert mirror_hits == [], f"Mirror URLs found in dependency/lock files: {mirror_hits}"
