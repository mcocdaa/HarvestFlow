---
title: Plugin Development Guide
description: Authoring typed HarvestFlow plugins with register(registry, context)
version: "2.0"
---

# Plugin Development Guide

> Status: active | Authority: ai-derived

HarvestFlow plugins register typed implementations against `PluginRegistry` (`backend/core/protocols.py`) instead of monkey-patching manager methods.

## 1. Entrypoint Contract

Every plugin package exposes a single function:

```python
from core.protocols import PluginContext, PluginRegistry

def register(registry: PluginRegistry, context: PluginContext) -> None:
    ...
```

`PluginContext` provides `plugin_key`, `settings` (`Settings`), `manifest` (`plugin.yaml` dict), `config` (`manifest["config"]`), and `plugin_path`.

## 2. Typed Protocols

| Protocol | Registration Method | Purpose |
| :--- | :--- | :--- |
| `SessionCollector` | `registry.register_collector(key, obj)` | `scan(folder_path)` discovers files; `can_parse(file_path)` + `parse(file_path)` parse custom formats (e.g. OpenClaw `.jsonl`). |
| `SessionScorer` | `registry.register_scorer(key, obj)` | `score(content)` returns `{"score": int (1-5), "tags": [...], "score_reasons": [...]}` or `None` to fall back to builtin scoring. |
| `SessionSanitizer` | `registry.register_sanitizer(key, obj)` | `sanitize(data)` redacts PII/secrets on parse and before persistence. |
| `ReviewExtension` | `registry.register_review_extension(key, obj)` | `extra_fields()` adds form schema to `GET /api/v1/reviewer/extra-fields`; `validate_review(session, action, extras)` returns an error string to reject or `None` to allow. |
| `BaseSecretsClient` | `registry.register_secrets_client(key, factory)` | Factory `(settings) -> BaseSecretsClient \| None` supplying an external secrets provider (e.g. Infisical). |
| Route registrar | `registry.register_routes(key, registrar)` | `(app: FastAPI) -> None` for mounting extra plugin endpoints. |

`PluginRegistry` validates protocol conformance at registration time (raising `TypeError` on invalid objects) and cleans up all entries for a plugin via `registry.unregister(plugin_key)` when disabled.

## 3. Minimal Scorer Example

```python
# plugins/curators/my_scorer/backend.py
class MyScorer:
    name = "my_scorer"

    def score(self, content: dict) -> dict:
        messages = content.get("messages", [])
        return {
            "score": 5 if len(messages) >= 10 else 3,
            "tags": ["custom"],
            "score_reasons": [f"messages={len(messages)}"],
        }

# plugins/curators/my_scorer/__init__.py
from core.protocols import PluginContext, PluginRegistry
from plugins.curators.my_scorer.backend import MyScorer

def register(registry: PluginRegistry, context: PluginContext) -> None:
    registry.register_scorer(context.plugin_key, MyScorer())
```

## 4. Registry Persistence (`plugins/plugins.yaml`)

Enabling or disabling a plugin via `POST /api/v1/plugins/enable|disable?key=<plugin_key>` updates `plugins/plugins.yaml` using structured YAML parsing and atomic file replacement (`os.replace`), and loads or unloads only the toggled plugin.

## 5. OpenClaw Extension Submodule

`plugins/plugin-openclaw-to-harvestflow/` is a separate TypeScript/OpenClaw extension submodule (not loaded by the Python backend) exposing `harvestflow_list`, `harvestflow_scan_import`, `harvestflow_evaluate`, and `harvestflow_review` against `/api/v1/*`. It shares HarvestFlow's `raw | curated | approved | rejected` status enum and `1–5` score scale.
