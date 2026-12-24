---
title: Architecture Guide
description: HarvestFlow layered architecture, AppContainer lifecycle, and design invariants
version: "2.0"
---

# HarvestFlow Architecture Guide

> Status: active | Authority: mixed (Part I user-approved; Part II ai-derived)

## Part I: User Design

*Persistent owner intent (`Authority: user-approved`). Surface tradeoffs and obtain explicit approval before changing any invariant below.*

### Dependency Direction & Plugin Isolation
- `api → managers → core`; reverse imports are forbidden (machine-enforced by AST tests).
- `plugins → core.protocols` / `core.settings` / `core.secrets_manager`; core, managers, and API routes never import concrete plugins.

### State Machine & Single Review Write Path
- Valid transitions (`SessionStatus` StrEnum):
  - `raw → curated`
  - `curated → approved | rejected`
  - `approved ↔ rejected`
- Only `approved` sessions are exported (`ShareGPT`, `Alpaca`, `OpenAI Messages`, `DPO`).
- All approval/rejection writes (manual review and automated approval) go through `SessionManager.apply_review()`, which validates transitions and `1–5` score bounds and writes status, `quality_manual_score`, optional `review_meta` / edited `content`, and an `audit_logs` record inside one atomic SQLite writer transaction.

### Scoring Scale & Auto-Approval
- Both auto and manual scores use an integer `1–5` scale (`MIN_SCORE=1`, `MAX_SCORE=5`).
- `CuratorManager` enforces `auto_approve_threshold` (default `5`, strictly bounded `1..5`). Registered `SessionScorer` plugins provide scores and rationales, while `CuratorManager` owns state persistence and threshold enforcement.

### Explicit Lifecycle & Single SQL Layer
- HarvestFlow has zero module-level mutable singletons and zero import-time I/O; runtime wiring goes through `AppContainer` + `pydantic-settings`.
- All SQLite queries live strictly inside `backend/core/database_manager.py`.

### File Deletion & Export Safety
- `SessionManager.delete_session()` only removes a backing file on disk when its resolved path stays strictly inside `DATA_DIR`.
- `ExporterManager.resolve_export_file()` rejects path traversal and non-`.jsonl` filenames outside `output_dir`.

## Part II: AI-Derived Implementation

*Replaceable implementation layer (`Authority: ai-derived`) serving Part I.*

### 1. Layered Overview

```text
frontend/ (React 19 + TypeScript + Ant Design 5)
  services → types → hooks → pages/components
                 │ HTTP REST (/api/v1)
                 ▼
backend/api/v1/ (FastAPI routers, Depends(get_*_manager))
                 │
                 ▼
backend/managers/ (Session / Collector / Curator / Reviewer / Exporter)
                 │
                 ▼
backend/core/ (Settings, AppContainer, PluginRegistry, PluginManager, SecretsManager, DatabaseManager)
                 ▲
plugins/ (register(registry, context) → typed protocols)
```

### 2. `AppContainer` & `pydantic-settings` Wiring

1. `Settings` (`backend/core/settings.py`) validates environment variables, optional `.env`, and CLI overrides via `pydantic-settings` (including strict `1–5` bounds for `auto_approve_threshold`, default `5`).
2. `AppContainer.from_settings(settings)` (`backend/core/container.py`) constructs an isolated runtime graph:
   - `PluginRegistry` + `PluginManager` (discovers `plugins/plugins.yaml`, loads enabled plugins via `register(registry, context)`)
   - `SecretsManager` (resolves plugin secrets client factory or falls back to `LocalSecretsClient`)
   - `DatabaseManager` (opens SQLite 1-writer + 4–8-reader WAL pool and runs schema/index setup)
   - Business managers (`SessionManager`, `CollectorManager`, `CuratorManager`, `ReviewerManager`, `ExporterManager`) wired by constructor injection
3. `create_app(settings=..., container=...)` (`backend/main.py`) attaches `app.state.container`, mounts explicitly registered v1 routers (`backend/api/v1/__init__.py`) behind Bearer auth (`require_api_key`), and binds FastAPI lifespan to `container.startup()` / `container.shutdown()`.
4. Routers receive managers strictly via FastAPI `Depends` providers in `backend/core/dependencies.py`.

### 3. Database Concurrency & Pagination

- `DatabasePool` (`backend/core/db.py`) uses WAL mode, 1 serialized writer with `RLock`, and 4–8 read-only (`PRAGMA query_only=ON`) reader connections with composite indexes (`(status, created_at DESC)`, `(created_at DESC, session_id DESC)`).
- `GET /api/v1/sessions` supports both Keyset cursor pagination (`cursor`, `next_cursor`, `has_more`) and offset pagination.

### 4. Frontend Conventions

- `frontend/src/services/client.ts` configures Axios with optional Bearer auth and unified error handling.
- Pages load async data via `useAsyncData<T>(fetcher, deps)` with stale-response cancellation.
- `ReviewWorkspace` supports keyboard-first triage (`T` toggles tool-call details, `E` edits the final assistant turn inline to record `(chosen, rejected)` pairs in `review_meta` for DPO export).
