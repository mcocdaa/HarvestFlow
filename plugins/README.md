# HarvestFlow Plugins

HarvestFlow extends collection, curation, sanitization, review, and secrets management through typed protocols registered into `PluginRegistry` (`backend/core/protocols.py`).

## Directory Structure

```text
plugins/
├── plugins.yaml                     # Structured plugin registry
├── collectors/openclaw/             # OpenClaw v3 JSONL collector (SessionCollector)
├── curators/openclaw/               # Explainable OpenClaw scorer (SessionScorer)
├── curators/pii_cleaner/            # PII & secret redaction (SessionSanitizer)
├── reviewers/example/               # Custom review fields + validation (ReviewExtension, disabled by default)
├── services/infisical/              # Infisical SDK secrets provider (BaseSecretsClient)
├── examples/                        # Starter templates for each plugin type
└── plugin-openclaw-to-harvestflow/  # OpenClaw agent TypeScript extension (git submodule)
```

## Plugin Entrypoint

Each backend plugin package exports `register(registry: PluginRegistry, context: PluginContext) -> None` in `__init__.py` and registers a typed implementation:

- `SessionCollector` (`scan`, `can_parse`, `parse`) → `registry.register_collector(key, obj)`
- `SessionScorer` (`score`) → `registry.register_scorer(key, obj)` (1–5 integer score scale)
- `SessionSanitizer` (`sanitize`) → `registry.register_sanitizer(key, obj)`
- `ReviewExtension` (`extra_fields`, `validate_review`) → `registry.register_review_extension(key, obj)`
- `BaseSecretsClient` factory → `registry.register_secrets_client(key, factory)`
- Extra FastAPI routes → `registry.register_routes(key, registrar)`

See [docs/project/plugin_development.md](../docs/project/plugin_development.md) for complete authoring examples.

## Enabling & Disabling Plugins

Toggle plugins via API (`POST /api/v1/plugins/enable?key=<plugin_key>` or `/disable`) or edit `plugins/plugins.yaml` directly. API toggles update `plugins/plugins.yaml` via structured YAML serialization + atomic replacement and hot-load or unload only the targeted plugin.
