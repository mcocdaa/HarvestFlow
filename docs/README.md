# HarvestFlow Documentation & Decision Ledger

Single entry point for binding owner decisions and active architecture, product, and plugin documents in `HarvestFlow`. Read this ledger before proposing architecture changes, modifying state/score contracts, altering database persistence, or authoring plugins.

## User-Approved Anchors (`Authority: user-approved`)

Binding decisions approved by the owner. Never override silently; surface tradeoffs and obtain explicit approval before changing any row.

| Domain | Binding Decision / Anchor | Scope | Date | Canonical Doc |
| :--- | :--- | :--- | :--- | :--- |
| **Local-First Scope** | Local-first AI agent trajectory curation pipeline (`collect -> score -> review -> export`); no cloud multi-tenant SaaS, crowdsourcing platform, model training runtime, or hardcoded third-party SDKs in core. | Entire repository | 2026-12-24 | [project/positioning.md](project/positioning.md#part-i-user-design) |
| **State Machine & Audit Trail** | Strict status transitions (`raw -> curated -> approved / rejected`); only `approved` sessions are exportable; every approval or rejection flows through `SessionManager.apply_review()` and records an atomic `audit_logs` row. | Backend managers & API | 2026-12-24 | [project/architecture_guide.md](project/architecture_guide.md#part-i-user-design) |
| **Explicit DI & Single SQL Layer** | Zero module-level mutable singletons or import-time I/O (`AppContainer` + `pydantic-settings`); all SQLite queries live strictly inside `backend/core/database_manager.py` (WAL pool + Keyset pagination). | `backend/core/`, `backend/managers/` | 2026-12-24 | [project/architecture_guide.md](project/architecture_guide.md#part-i-user-design) |
| **Score Scale & Plugin Direction** | Integer `1–5` score scale everywhere (default `AUTO_APPROVE_THRESHOLD=5`); strict dependency direction `api -> managers -> core` and `plugins -> core.protocols` (core never imports concrete plugins). | Backend, frontend, OpenClaw submodule | 2026-12-24 | [project/architecture_guide.md](project/architecture_guide.md#part-i-user-design) · [project/plugin_development.md](project/plugin_development.md) |

## Active Docs Routing Table

Every tracked Markdown document under `docs/` and key subproject entry points must appear here with a concrete read trigger.

| Document | Status | Authority | When to Read (Trigger) |
| :--- | :---: | :--- | :--- |
| [project/positioning.md](project/positioning.md) | `active` | `mixed (Part I user-approved; Part II ai-derived)` | Before proposing new product features, scope changes, or external integrations. |
| [project/architecture_guide.md](project/architecture_guide.md) | `active` | `mixed (Part I user-approved; Part II ai-derived)` | Before changing `AppContainer` lifecycle, DB pool/queries, session state transitions, or API layering. |
| [project/plugin_development.md](project/plugin_development.md) | `active` | `ai-derived` | Before authoring or changing `SessionCollector`, `SessionScorer`, `SessionSanitizer`, `ReviewExtension`, or `BaseSecretsClient` plugins. |
| [project/plugin_structure.md](project/plugin_structure.md) | `active` | `ai-derived` | Before modifying `plugins/plugins.yaml`, `plugin.yaml` manifests, or plugin directory layout. |
| [project/index.md](project/index.md) | `active` | `ai-derived` | When browsing human-facing project overview links under `docs/project/`. |
| [index.md](index.md) | `active` | `ai-derived` | When navigating top-level documentation entry links for external readers. |
| [plugins/plugin-openclaw-to-harvestflow/AGENTS.md](../plugins/plugin-openclaw-to-harvestflow/AGENTS.md) | `active` | `ai-derived` | Before modifying OpenClaw extension tools, config keys, or `/api/v1/*` client contracts. |
