# HarvestFlow — Notes for Coding Agents

Local-first AI agent trajectory curation, explainable scoring, human review, and SFT/DPO dataset export platform (`FastAPI` + `SQLite` + `React 19`). User guide: [README.md](README.md).

## Core Architecture & Invariants

- **Strict state machine**: `raw → curated → approved / rejected`. Only `approved` sessions are exportable. Every review decision (human or auto-approve) passes through `SessionManager.apply_review()` and records an `audit_logs` row.
- **Explicit lifecycle (`AppContainer`)**: No module-level mutable singletons or import-time I/O. Configuration is validated by `pydantic-settings` (`backend/core/settings.py`) and wired into `AppContainer` (`backend/core/container.py`), stored on `app.state.container`, and injected into FastAPI routes via `backend/core/dependencies.py`.
- **Single SQL layer**: All SQLite queries live in `backend/core/database_manager.py` (1-writer + 4–8-reader WAL pool + Keyset pagination). Never execute raw SQL outside it.
- **Strict dependency direction**: `api → managers → core`; `plugins → core.protocols` / `core.settings`. Core, managers, and API routes must never import concrete plugins.
- **Typed plugin protocols**: Plugins implement `register(registry, context)` and register typed `SessionCollector`, `SessionScorer`, `SessionSanitizer`, `ReviewExtension`, or `BaseSecretsClient` factories into `PluginRegistry` (`backend/core/protocols.py`). Plugin enable/disable state is persisted structurally via atomic YAML replacement (`plugins/plugins.yaml`).
- **Score & status contract**: Quality scores use an integer `1–5` scale everywhere (backend, OpenAPI, frontend, OpenClaw submodule). Default `AUTO_APPROVE_THRESHOLD` is `5` (bounded `1..5`); `CuratorManager` enforces auto-approval bounds strictly.
- **Hygiene**: Never commit `.env`, `data/`, SQLite DB files, machine-local paths, or package mirror URLs in lockfiles.

## Documentation Map

- [docs/project/architecture_guide.md](docs/project/architecture_guide.md) — Layered architecture, `AppContainer` lifecycle, DB pool, and state invariants (read before changing backend structure).
- [docs/project/plugin_development.md](docs/project/plugin_development.md) — Typed plugin protocols, `register(registry, context)`, and OpenClaw submodule integration (read before authoring or modifying plugins).
- [docs/project/positioning.md](docs/project/positioning.md) — Product scope and non-goals.
- [plugins/plugin-openclaw-to-harvestflow/AGENTS.md](plugins/plugin-openclaw-to-harvestflow/AGENTS.md) — OpenClaw client/tool submodule contract and tests.

## Commands

```bash
# Backend (uv; single source backend/pyproject.toml + backend/uv.lock)
cd backend
uv run --frozen ruff check . ../plugins
uv run --frozen pytest -q

# Frontend (React 19 + Ant Design 5 + Vitest)
cd ../frontend
npm run lint
npm test -- --run
npm run build

# OpenClaw extension submodule
cd ../plugins/plugin-openclaw-to-harvestflow
npm test

# Full local stack
cd ../..
./scripts/start.sh local full   # Stop with ./scripts/stop.sh local
```

## Pre-Commit Verification

- [ ] `cd backend && uv run --frozen ruff check . ../plugins && uv run --frozen pytest -q` passes (includes contract, architecture-boundary, and host-path guards).
- [ ] `cd frontend && npm run lint && npm test -- --run && npm run build` passes.
- [ ] `cd plugins/plugin-openclaw-to-harvestflow && npm test` passes when touching API contracts or the submodule.
- [ ] `git status` confirms no untracked local `.env`, database, or temporary session files.
