---
title: Documentation Index
description: HarvestFlow documentation index
version: "3.0"
---

# HarvestFlow Documentation

> Status: active | Authority: ai-derived

- [Decision & Doc Ledger](README.md) — Binding owner anchors and active documentation routing table.
- [README](../README.md) / [简体中文](../README_CN.md) — Product overview, Quick Start, REST API examples, and configuration reference.
- [AGENTS.md](../AGENTS.md) — Always-loaded engineering invariants and verification commands for coding agents.
- [Project Docs](project/index.md):
  - [positioning.md](project/positioning.md) — Product positioning, target workflows, and explicit non-goals.
  - [architecture_guide.md](project/architecture_guide.md) — `AppContainer` lifecycle, `pydantic-settings`, SQLite pool, state machine, and dependency boundaries.
  - [plugin_structure.md](project/plugin_structure.md) — Plugin directory layout, `plugin.yaml`, and structured `plugins.yaml`.
  - [plugin_development.md](project/plugin_development.md) — Authoring typed `SessionCollector`, `SessionScorer`, `SessionSanitizer`, `ReviewExtension`, and `BaseSecretsClient` plugins.
- [Backend Reference](../backend/README.md) — Backend directory map and local `uv` workflow.
- [Plugin Reference](../plugins/README.md) — Built-in plugins and OpenClaw extension overview.
