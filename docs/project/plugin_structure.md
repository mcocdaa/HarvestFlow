---
title: Plugin Structure
description: Directory layout, plugin.yaml manifest, and plugins.yaml registry
version: "2.0"
---

# Plugin Structure

> Status: active | Authority: ai-derived

## Directory Layout

```text
plugins/
├── plugins.yaml                     # Structured plugin registry (enabled/path)
├── collectors/
│   └── openclaw/                    # OpenClaw v3 JSONL collector (SessionCollector)
│       ├── __init__.py              # register(registry, context)
│       ├── plugin.yaml              # Manifest (name, type, version, secrets, config)
│       └── backend.py
├── curators/
│   ├── openclaw/                    # Explainable OpenClaw scorer (SessionScorer)
│   └── pii_cleaner/                 # PII & secret redaction (SessionSanitizer)
├── reviewers/
│   └── example/                     # Schema-driven review extension (ReviewExtension, disabled by default)
├── services/
│   └── infisical/                   # Infisical secrets client factory (BaseSecretsClient)
├── examples/                        # Minimal protocol templates
└── plugin-openclaw-to-harvestflow/  # OpenClaw TypeScript agent extension (git submodule)
```

## Registry (`plugins/plugins.yaml`)

```yaml
plugins:
  collectors/openclaw:
    enabled: true
  curators/openclaw:
    enabled: true
  curators/pii_cleaner:
    enabled: true
  reviewers/example:
    enabled: false
  services/infisical:
    enabled: true
```

## Manifest (`plugin.yaml`)

```yaml
name: OpenClaw Collector
type: collector
version: 1.0.0
description: Collects and parses OpenClaw v3 JSONL sessions
author: HarvestFlow

secrets: []

config:
  min_message_count: 5
```
